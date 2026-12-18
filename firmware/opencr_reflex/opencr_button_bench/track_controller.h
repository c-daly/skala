#pragma once

#include <errno.h>
#include <limits.h>
#include "motor_inventory.h"
#include "wdg.h"

// The existing inventory and this session share Serial3 and the rail, exclusively.
// All new motion commands are in motor ID order, independent of chassis mounting.
class TrackController {
 public:
  bool active() const { return phase_ != Phase::off; }
  const char* fault() const { return fault_; }

  void open(uint32_t now, dynamixel::PortHandler* port) {
    if (active()) return;
    port_ = port;
    packet_ = dynamixel::PacketHandler::getPacketHandler(2.0);
    baud_ = 57600;
    Serial3.begin(baud_);
    fault_ = nullptr;
    phase_ = Phase::power_up;
    since_ = now;
    digitalWrite(BDPIN_DXL_PWR_EN, HIGH);
  }

  void close() {
    if (!active()) return;
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    phase_ = Phase::off;
    Serial3.begin(port_->getBaudRate());
  }

  // Called once per loop. Only new velocity commands renew the motion lease.
  void poll(uint32_t now) {
    if (!active() || fault_) return;
    if (phase_ == Phase::power_up && now - since_ >= 1000) {
      phase_ = Phase::idle;
      host_serial().println("track ready");
    } else if (phase_ == Phase::preflight) {
      prepare(now);
    } else if (phase_ == Phase::drive) {
      if (now - last_velocity_ >= 250) fail("velocity timeout");
      else if (now - last_feedback_ >= 50) {
        last_feedback_ = now;
        feedback(feedback_id_);
        feedback_id_ = 3 - feedback_id_;
      }
    }
  }

  void command(char* line, uint32_t now) {
    if (fault_ || phase_ == Phase::power_up) return;
    if (strcmp(line, "ENABLE") == 0 && phase_ == Phase::idle) {
      if (baud_ != 57600) { host_serial().println("track error drive requires 57600"); return; }
      phase_ = Phase::preflight;
      step_ = 0;
      motor_ = 1;
      return;
    }
    if (strcmp(line, "ZERO") == 0 && phase_ == Phase::drive) {
      velocity(0, 0, now);
      return;
    }
    long args[4];
    if (parse(line, "VEL ", args, 2) && phase_ == Phase::drive) {
      if (args[0] < -21 || args[0] > 21 || args[1] < -21 || args[1] > 21)
        return fail("velocity range");
      velocity(args[0], args[1], now);
      return;
    }
    if (phase_ != Phase::idle) return;
    if (parse(line, "FB ", args, 1) && trackId(args[0])) {
      feedback(args[0]);
    } else if (parse(line, "GET ", args, 3) && args[0] >= 0 && args[0] <= 252 &&
               args[1] >= 0 && args[1] <= 1020 && widthOk(args[2])) {
      uint32_t value = 0;
      if (!read(args[0], args[1], args[2], value, true)) return;
      auto& out = host_serial();
      out.print("track value "); out.println(value);
    } else if (parse(line, "BAUD ", args, 1) && MotorInventory::supportsBaud(args[0])) {
      baud_ = args[0];
      Serial3.begin(baud_);
      host_serial().println("track baud set");
    } else if (parse(line, "REBOOT ", args, 1) && trackId(args[0])) {
      uint32_t torque;
      if (!read(args[0], 64, 1, torque, true)) return;
      if (torque) { host_serial().println("track error torque on"); return; }
      uint8_t error = 0;
      int rc = packet_->reboot(port_, args[0], &error);
      if (checked(rc, error, args[0], 64)) host_serial().println("track rebooted");
    } else if (parse(line, "SET ", args, 4) && trackId(args[0])) {
      configure(args[0], args[1], args[2], args[3]);
    } else {
      host_serial().println("track error invalid command");
    }
  }

 private:
  enum class Phase { off, power_up, idle, preflight, drive };
  Phase phase_ = Phase::off;
  const char* fault_ = nullptr;
  dynamixel::PortHandler* port_ = nullptr;
  dynamixel::PacketHandler* packet_ = nullptr;
  uint32_t baud_ = 57600;
  uint32_t since_ = 0, last_velocity_ = 0, last_feedback_ = 0;
  uint8_t step_ = 0, motor_ = 1, feedback_id_ = 1;
  bool watchdog_started_ = false;

  static bool trackId(long id) { return id == 1 || id == 2; }
  static bool widthOk(long width) { return width == 1 || width == 2 || width == 4; }

  static bool parse(const char* line, const char* prefix, long* args, uint8_t count) {
    const size_t len = strlen(prefix);
    if (strncmp(line, prefix, len) != 0) return false;
    const char* next = line + len;
    for (uint8_t i = 0; i < count; ++i) {
      if (*next != '-' && (*next < '0' || *next > '9')) return false;
      char* end;
      errno = 0;
      args[i] = strtol(next, &end, 10);
      if (errno || end == next) return false;
      if (i + 1 == count) return *end == '\0';
      if (*end != ' ') return false;
      next = end + 1;
    }
    return false;
  }

  static uint32_t unpack(const uint8_t* data, uint8_t len) {
    uint32_t value = 0;
    for (uint8_t i = 0; i < len; ++i) value |= uint32_t(data[i]) << (8 * i);
    return value;
  }
  static void pack(uint8_t* data, uint32_t value, uint8_t len) {
    for (uint8_t i = 0; i < len; ++i) data[i] = uint8_t(value >> (8 * i));
  }

  void fail(const char* reason) {
    // Cut power before serial output, including ambiguous writes and lost replies.
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    digitalWrite(7, LOW);
    fault_ = reason;
    host_serial().print("track fault "); host_serial().println(reason);
  }

  bool checked(int rc, uint8_t error, uint8_t id, uint16_t address) {
    if (rc == COMM_SUCCESS && !error) return true;
    fail("motor transaction");
    auto& out = host_serial();
    out.print("track bus id="); out.print(id);
    out.print(" address="); out.print(address);
    out.print(" result="); out.print(rc);
    out.print(" status="); out.println(error);
    return false;
  }

  bool read(uint8_t id, uint16_t addr, uint8_t width, uint32_t& value, bool diagnostic = false) {
    uint8_t data[4] = {}, error = 0;
    int rc = packet_->readTxRx(port_, id, addr, width, data, &error);
    if (diagnostic && rc == COMM_SUCCESS && error == 0x80) {
      host_serial().println("track warning motor hardware alert");
    } else if (diagnostic && (rc != COMM_SUCCESS || error)) {
      host_serial().print("track error read rc="); host_serial().print(rc);
      host_serial().print(" status="); host_serial().println(error);
      return false;
    } else if (!checked(rc, error, id, addr)) return false;
    value = unpack(data, width);
    return true;
  }

  bool write(uint8_t id, uint16_t addr, uint8_t width, uint32_t value) {
    uint8_t data[4], error = 0;
    pack(data, value, width);
    int rc = packet_->writeTxRx(port_, id, addr, width, data, &error);
    return checked(rc, error, id, addr);
  }

  void configure(uint8_t id, long addr, long width, long value) {
    // EEPROM changes are explicit and idempotent. Torque, live goals and ID
    // changes have their own commands and cannot go through this path.
    bool allowed = (addr == 11 && width == 1 && (value == 1 || value == 3)) ||
                   (addr == 10 && width == 1 && (value == 0 || value == 1)) ||
                   (addr == 65 && width == 1 && (value == 0 || value == 1)) ||
                   (addr == 98 && width == 1 && value >= 0 && value <= 25) ||
                   (addr == 108 && width == 4 && value >= 1 && value <= 10);
    if (!allowed) { host_serial().println("track error unsupported setting"); return; }
    uint32_t model, torque, previous;
    if (!read(id, 0, 2, model) || !read(id, 64, 1, torque)) return;
    if (model != 1060 || torque) return fail("configuration preflight");
    if (!read(id, addr, width, previous)) return;
    if (previous != uint32_t(value)) {
      if (!write(id, addr, width, value) || !read(id, addr, width, previous)) return;
      if (previous != uint32_t(value)) return fail("setting readback");
    }
    host_serial().println("track configured");
  }

  void prepare(uint32_t now) {
    // Finish both motors' checks and zero their goals before enabling either.
    uint32_t value = 0;
    switch (step_) {
      case 0: if (!read(motor_, 0, 2, value)) return;
              if (value != 1060) return fail("expected XL430");
              break;
      case 1: if (!read(motor_, 64, 1, value)) return;
              if (value) return fail("expected torque off");
              break;
      case 2: if (!read(motor_, 11, 1, value)) return;
              if (value != 1) return fail("set velocity mode first");
              break;
      case 3: if (!read(motor_, 10, 1, value)) return;
              if (value > 1) return fail("unsupported drive mode");
              break;
      case 4: if (!read(motor_, 12, 1, value)) return;
              if (trackId(value)) return fail("secondary ID overlaps drive");
              break;
      case 5: if (!read(motor_, 146, 1, value)) return;
              if (value >= 60) return fail("motor temperature");
              break;
      case 6: if (!write(motor_, 104, 4, 0)) return; break;
      case 7: if (!read(motor_, 104, 4, value)) return;
              if (value) return fail("nonzero initial goal");
              break;
      case 8: if (!write(motor_, 108, 4, 2)) return; break;
      case 9: if (!write(motor_, 98, 1, 25)) return; break;
      case 10:
        if (!watchdog_started_) {
          if (!wdg_setup(2000)) return fail("controller watchdog");
          watchdog_started_ = true;
        }
        if (!write(motor_, 64, 1, 1)) return;
        break;
      default: return fail("preflight state");
    }
    if (motor_ == 1) { motor_ = 2; return; }
    motor_ = 1;
    if (++step_ == 11) {
      last_velocity_ = last_feedback_ = now;
      feedback_id_ = 1;
      phase_ = Phase::drive;
      host_serial().println("track enabled");
    }
  }

  void velocity(int32_t one, int32_t two, uint32_t now) {
    // Broadcast sync-write can also address shadow IDs. Preflight excludes
    // aliases on this two-XL430 bus. Feedback checks each motor separately.
    if (now - last_velocity_ >= 250) return fail("velocity timeout");
    uint8_t params[10] = {1, 0, 0, 0, 0, 2, 0, 0, 0, 0};
    pack(params + 1, uint32_t(one), 4);
    pack(params + 6, uint32_t(two), 4);
    int rc = packet_->syncWriteTxOnly(port_, 104, 4, params, sizeof(params));
    if (!checked(rc, 0, BROADCAST_ID, 104)) return;
    last_velocity_ = now;
  }

  void feedback(uint8_t id) {
    uint8_t data[23], error = 0;
    int rc = packet_->readTxRx(port_, id, 124, sizeof(data), data, &error);
    if (!checked(rc, error, id, 124)) return;
    if (data[22] >= 60 && phase_ == Phase::drive) return fail("motor temperature");
    auto& out = host_serial();
    out.print("track feedback id="); out.print(id);
    out.print(" ms="); out.print(millis());
    out.print(" position="); out.print(int32_t(unpack(data + 8, 4)));
    out.print(" velocity="); out.print(int32_t(unpack(data + 4, 4)));
    out.print(" load="); out.print(int16_t(unpack(data + 2, 2)));
    out.print(" pwm="); out.print(int16_t(unpack(data, 2)));
    out.print(" decivolts="); out.print(unpack(data + 20, 2));
    out.print(" temp_c="); out.print(data[22]);
    out.print(" temp_warning="); out.println(data[22] >= 50);
  }
};
