#include <Arduino.h>

#include "host_serial.h"
#include <string.h>

#include "motor_inventory.h"
#include "imu_diagnostic.h"
#include "track_controller.h"

namespace {
constexpr uint32_t debounce_ms = 25;
constexpr uint32_t report_interval_ms = 1000;
constexpr uint32_t command_timeout_ms = 250;
constexpr uint8_t relay_enable_pin = 7;
constexpr uint8_t external_stop_pin = 8;

struct Button {
  uint8_t pin;
  bool stable = false;
  bool sampled = false;
  uint32_t changed_at = 0;
  uint32_t edges = 0;
  uint32_t stable_edges = 0;
  uint32_t last_high_ms = 0;

  explicit Button(uint8_t pin_number) : pin(pin_number) {}

  void begin(uint8_t mode) {
    pinMode(pin, mode);
    stable = sampled = digitalRead(pin) == HIGH;
    changed_at = millis();
  }

  bool update(uint32_t now) {
    const bool pressed = digitalRead(pin) == HIGH;
    if (pressed != sampled) {
      if (sampled) last_high_ms = now - changed_at;
      sampled = pressed;
      ++edges;
      changed_at = now;
    }
    if (sampled == stable || now - changed_at < debounce_ms) {
      return false;
    }
    stable = sampled;
    ++stable_edges;
    return true;
  }

  void report(const char* name, uint32_t now) const {
    auto& out = host_serial();
    out.print("input "); out.print(name);
    out.print(" raw="); out.print(sampled);
    out.print(" stable="); out.print(stable);
    out.print(" edges="); out.print(edges);
    out.print(" stable_edges="); out.print(stable_edges);
    out.print(" age_ms="); out.print(now - changed_at);
    out.print(" last_high_ms="); out.println(last_high_ms);
  }
};

Button stop_button(BDPIN_PUSH_SW_1);
Button acknowledge_button(BDPIN_PUSH_SW_2);
Button external_stop(external_stop_pin);
MotorInventory motor_inventory;
TrackController tracks;
ImuDiagnostic imu_diagnostic;
bool stop_latched = false;
bool armed = false;
uint32_t last_command = 0;
uint32_t last_report = 0;
const char* last_stop_cause = "none";
uint32_t last_stop_at = 0;
uint32_t trip_count = 0;
bool armed_at_trip = false;
struct StopEvent {
  uint32_t at;
  uint8_t raw, stable;
  bool latched, armed;
};
constexpr uint8_t event_capacity = 16;
StopEvent events[event_capacity];
uint8_t event_next = 0;
uint8_t event_count = 0;

void record_stop_event(uint32_t now) {
  // The low three bits represent D8, SW1 and SW2, respectively.
  const uint8_t raw = external_stop.sampled | (stop_button.sampled << 1) |
                      (acknowledge_button.sampled << 2);
  const uint8_t stable = external_stop.stable | (stop_button.stable << 1) |
                         (acknowledge_button.stable << 2);
  if (event_count) {
    const auto& prev = events[(event_next + event_capacity - 1) % event_capacity];
    if (raw == prev.raw && stable == prev.stable && stop_latched == prev.latched &&
        armed == prev.armed) return;
  }
  events[event_next] = {now, raw, stable, stop_latched, armed};
  event_next = (event_next + 1) % event_capacity;
  if (event_count < event_capacity) ++event_count;
}

void latch_stop(bool sw1, bool d8, uint32_t now) {
  if (!stop_latched) {
    if (sw1 && d8) last_stop_cause = "sw1+d8";
    else if (sw1) last_stop_cause = "sw1";
    else if (d8) last_stop_cause = "d8";
    else last_stop_cause = "timeout";
    last_stop_at = now;
    armed_at_trip = armed;
    ++trip_count;
  }
  stop_latched = true;
}

void report_diagnostics(uint32_t now) {
  // D8 is PC2 on OpenCR. MODER and PUPDR each use two bits per pin.
  auto& out = host_serial();
  out.print("stop last=");
  out.print(last_stop_cause);
  out.print(" at_ms=");
  out.print(last_stop_at);
  out.print(" trips="); out.print(trip_count);
  out.print(" armed_at_trip="); out.print(armed_at_trip);
  out.print(" latched="); out.println(stop_latched);
  out.print("board uptime_ms="); out.print(now);
  out.print(" input_V="); out.print(getPowerInVoltage());
  out.print(" d7="); out.print(digitalRead(relay_enable_pin));
  out.print(" dxl_enable="); out.println(digitalRead(BDPIN_DXL_PWR_EN));
  out.print("gpio d8_pc2="); out.print((GPIOC->IDR >> 2) & 1);
  out.print(" pc2_mode=");
  out.print((GPIOC->MODER >> 4) & 3);
  out.print(" pc2_pull=");
  out.println((GPIOC->PUPDR >> 4) & 3);
  stop_button.report("sw1", now);
  acknowledge_button.report("sw2", now);
  external_stop.report("d8", now);
  for (uint8_t i = 0; i < event_count; ++i) {
    const auto& e = events[(event_next + event_capacity - event_count + i) % event_capacity];
    out.print("event ms="); out.print(e.at);
    out.print(" raw_mask="); out.print(e.raw);
    out.print(" stable_mask="); out.print(e.stable);
    out.print(" latched="); out.print(e.latched);
    out.print(" armed="); out.println(e.armed);
  }
  motor_inventory.reportDiscovery();
  out.println("diagnostics complete");
}

bool service_commands(uint32_t now, int& inventory_request, uint32_t& ping_baud) {
  static char command[72];
  static size_t length = 0;
  static bool overflow = false;
  bool changed = false;
  for (uint8_t remaining = 32; remaining && host_serial().available(); --remaining) {
    const int byte = host_serial().read();
    if (byte == '\r') continue;
    if (byte != '\n') {
      if (length < sizeof(command) - 1 && byte > 0) {
        command[length++] = static_cast<char>(byte);
      } else {
        overflow = true;
      }
      continue;
    }

    command[length] = '\0';
    if (!overflow) {
      if (strcmp(command, "STOP") == 0) {
        digitalWrite(relay_enable_pin, LOW);
        tracks.close();
        motor_inventory.stop();
        if (!stop_latched) {
          latch_stop(false, false, now);
          last_stop_cause = "host stop";
        }
        armed = false;
        inventory_request = -1;
        changed = true;
      } else if (strcmp(command, "HELP") == 0) {
        host_serial().println("skala-track v=1 HELP INFO STAT? POWER? DIAG? IMU ARM DISARM STOP KEEPALIVE TRACK? TRACK ENABLE ZERO VEL FB GET SET BAUD REBOOT DISCOVER ASSIGN2 inventory");
      } else if (strcmp(command, "STAT?") == 0) {
        changed = true;
      } else if (strcmp(command, "POWER?") == 0) {
        host_serial().print("power input_V="); host_serial().print(getPowerInVoltage());
        host_serial().print(" rail="); host_serial().println(digitalRead(BDPIN_DXL_PWR_EN));
      } else if (strcmp(command, "TRACK?") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("track supported");
      } else if (strcmp(command, "INFO") == 0) {
        host_serial().println("skala-bench transport=uart1 baud=115200 format=8N1 diagnostics=imu1");
      } else if (strcmp(command, "DIAG?") == 0 && !armed) {
        report_diagnostics(now);
      } else if (strcmp(command, "IMU") == 0 && (!armed || imu_diagnostic.initialized())) {
        imu_diagnostic.report();
      } else if (strcmp(command, "CAPS") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("inventory supported");
      } else if (strcmp(command, "READ57?") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("inventory supported");
      } else if (strcmp(command, "ASSIGN2?") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("assignment supported");
      } else if (strcmp(command, "DISCOVER?") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("discovery supported");
      } else if (strcmp(command, "ARM") == 0 && !stop_latched && !armed) {
        armed = true;
        last_command = now;
        changed = true;
      } else if (strcmp(command, "KEEPALIVE") == 0 && armed) {
        last_command = now;
      } else if (strcmp(command, "DISARM") == 0 && armed) {
        digitalWrite(relay_enable_pin, LOW);
        tracks.close();
        motor_inventory.stop();
        inventory_request = -1;
        armed = false;
        changed = true;
      } else if (armed && strcmp(command, "TRACK") == 0 && !motor_inventory.active() &&
                 inventory_request < 0 && motor_inventory.supported()) {
        tracks.open(now, motor_inventory.port());
      } else if (armed && tracks.active()) {
        tracks.command(command, now);
      } else if (armed && strcmp(command, "DISCOVER") == 0) {
        inventory_request = BROADCAST_ID;
        ping_baud = 0;
      } else if (armed && strcmp(command, "ASSIGN2") == 0) {
        inventory_request = MotorInventory::assign_second_id;
      } else if (armed && strncmp(command, "PING ", 5) == 0) {
        char* end;
        unsigned long baud = strtoul(command + 5, &end, 10);
        if (*end == '\0' && motor_inventory.supportsBaud(baud)) {
          inventory_request = BROADCAST_ID;
          ping_baud = baud;
        }
      } else if (armed && (strcmp(command, "READ1") == 0 || strcmp(command, "READ2") == 0)) {
        inventory_request = static_cast<uint8_t>(command[4] - '0');
        ping_baud = 0;
      } else if (armed && (strncmp(command, "READ ", 5) == 0 || strncmp(command, "READ57 ", 7) == 0)) {
        const bool slow = command[4] == '5';
        const char* digits = command + (slow ? 7 : 5);
        char* end;
        unsigned long id = strtoul(digits, &end, 10);
        if (*digits >= '0' && *digits <= '9' && *end == '\0' && id <= 252) {
          inventory_request = id;
          ping_baud = slow ? 57600 : 0;
        }
      }
    }
    length = 0;
    overflow = false;
  }
  return changed;
}
}  // namespace

void setup() {
  digitalWrite(relay_enable_pin, LOW);
  pinMode(relay_enable_pin, OUTPUT);
  stop_button.begin(INPUT);
  acknowledge_button.begin(INPUT);
  external_stop.begin(INPUT_PULLUP);
  motor_inventory.begin();
  if (external_stop.sampled || stop_button.sampled) {
    latch_stop(stop_button.sampled, external_stop.sampled, millis());
  }
  host_serial().begin(host_baud);
}

void loop() {
  wdg_refresh();
  const uint32_t now = millis();
  const bool stop_changed = stop_button.update(now);
  const bool acknowledge_changed = acknowledge_button.update(now);
  const bool external_changed = external_stop.update(now);
  const bool was_armed = armed;

  const bool sw1_stop = stop_button.sampled || stop_button.stable;
  const bool d8_stop = external_stop.sampled || external_stop.stable;
  if (sw1_stop || d8_stop) {
    latch_stop(sw1_stop, d8_stop, now);
  } else if (armed && now - last_command >= command_timeout_ms) {
    latch_stop(false, false, now);
  } else if (acknowledge_changed && acknowledge_button.stable) {
    stop_latched = false;
  }

  if (stop_latched) {
    tracks.close();
    motor_inventory.stop();
    armed = false;
    digitalWrite(relay_enable_pin, LOW);
  }
  int inventory_request = -1;
  uint32_t ping_baud = 0;
  const bool command_changed = service_commands(now, inventory_request, ping_baud);
  digitalWrite(relay_enable_pin, armed ? HIGH : LOW);
  if (armed) {
    if (tracks.active()) {
      tracks.poll(now);
      if (tracks.fault()) {
        latch_stop(false, false, now);
        last_stop_cause = tracks.fault();
        tracks.close();
        armed = false;
        digitalWrite(relay_enable_pin, LOW);
      }
    } else if (inventory_request >= 0) {
      motor_inventory.start(inventory_request, now, ping_baud);
    }
    if (motor_inventory.poll(now)) {
      armed = false;
      digitalWrite(relay_enable_pin, LOW);
    }
  } else {
    tracks.close();
    motor_inventory.stop();
  }
  record_stop_event(now);

  if (stop_changed || acknowledge_changed || external_changed ||
      command_changed || was_armed != armed || now - last_report >= report_interval_ms) {
    last_report = now;
    host_serial().print(armed ? "bench armed sw1=" : "bench disarmed sw1=");
    host_serial().print(stop_button.stable ? "pressed" : "released");
    host_serial().print(" sw2=");
    host_serial().print(acknowledge_button.stable ? "pressed" : "released");
    host_serial().print(" d8=");
    host_serial().print(external_stop.stable ? "open" : "closed");
    host_serial().print(armed ? " d7=high" : " d7=low");
    host_serial().print(" simulated_stop=");
    host_serial().println(stop_latched ? "latched" : "clear");
  }
}
