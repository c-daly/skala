#include <Arduino.h>

#include "host_serial.h"
#include <string.h>

#include "motor_inventory.h"
#include "imu_diagnostic.h"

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

  explicit Button(uint8_t pin_number) : pin(pin_number) {}

  void begin(uint8_t mode) {
    pinMode(pin, mode);
    stable = sampled = digitalRead(pin) == HIGH;
    changed_at = millis();
  }

  bool update(uint32_t now) {
    const bool pressed = digitalRead(pin) == HIGH;
    if (pressed != sampled) {
      sampled = pressed;
      changed_at = now;
    }
    if (sampled == stable || now - changed_at < debounce_ms) {
      return false;
    }
    stable = sampled;
    return true;
  }
};

Button stop_button(BDPIN_PUSH_SW_1);
Button acknowledge_button(BDPIN_PUSH_SW_2);
Button external_stop(external_stop_pin);
MotorInventory motor_inventory;
ImuDiagnostic imu_diagnostic;
bool stop_latched = false;
bool armed = false;
uint32_t last_command = 0;
uint32_t last_report = 0;

bool service_commands(uint32_t now, uint8_t& inventory_request) {
  static char command[16];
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
      if (strcmp(command, "INFO") == 0) {
        host_serial().println("skala-bench transport=uart1 baud=115200 format=8N1 diagnostics=imu1");
      } else if (strcmp(command, "IMU") == 0 && !armed) {
        imu_diagnostic.report();
      } else if (strcmp(command, "CAPS") == 0 && !armed && motor_inventory.supported()) {
        host_serial().println("inventory supported");
      } else if (strcmp(command, "ARM") == 0 && !stop_latched && !armed) {
        armed = true;
        last_command = now;
        changed = true;
      } else if (strcmp(command, "KEEPALIVE") == 0 && armed) {
        last_command = now;
      } else if (strcmp(command, "DISARM") == 0 && armed) {
        armed = false;
        changed = true;
      } else if (armed && (strcmp(command, "READ1") == 0 || strcmp(command, "READ2") == 0)) {
        inventory_request = static_cast<uint8_t>(command[4] - '0');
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
  stop_latched = external_stop.sampled || stop_button.sampled;
  host_serial().begin(host_baud);
}

void loop() {
  const uint32_t now = millis();
  const bool stop_changed = stop_button.update(now);
  const bool acknowledge_changed = acknowledge_button.update(now);
  const bool external_changed = external_stop.update(now);
  const bool was_armed = armed;

  if (stop_button.sampled || stop_button.stable || external_stop.sampled || external_stop.stable) {
    stop_latched = true;
  } else if (armed && now - last_command >= command_timeout_ms) {
    stop_latched = true;
  } else if (acknowledge_changed && acknowledge_button.stable) {
    stop_latched = false;
  }

  if (stop_latched) {
    armed = false;
    digitalWrite(relay_enable_pin, LOW);
  }
  uint8_t inventory_request = 0;
  const bool command_changed = service_commands(now, inventory_request);
  digitalWrite(relay_enable_pin, armed ? HIGH : LOW);
  if (armed) {
    if (inventory_request != 0) motor_inventory.start(inventory_request, now);
    if (motor_inventory.poll(now)) {
      armed = false;
      digitalWrite(relay_enable_pin, LOW);
    }
  } else {
    motor_inventory.stop();
  }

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
