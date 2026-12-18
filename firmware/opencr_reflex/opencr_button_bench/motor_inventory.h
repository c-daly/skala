#pragma once

#include <Arduino.h>

#include "host_serial.h"

// OpenCR's Arduino macros collide with the C++ headers used by the SDK.
#undef min
#undef max
#include <DynamixelSDK.h>

class MotorInventory {
 public:
  // Internal request value outside the on-wire DYNAMIXEL ID range.
  static constexpr int assign_second_id = 256;
  void begin() {
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    pinMode(BDPIN_DXL_PWR_EN, OUTPUT);
    port_ = dynamixel::PortHandler::getPortHandler("");
    packet_ = dynamixel::PacketHandler::getPacketHandler(2.0);
    ready_ = port_->setBaudRate(1000000);
  }

  dynamixel::PortHandler* port() const { return port_; }
  bool active() const { return active_; }
  bool supported() const { return ready_; }

  static bool supportsBaud(uint32_t baud) {
    const uint32_t rates[] = {9600, 57600, 115200, 1000000, 2000000, 3000000, 4000000, 4500000};
    for (uint32_t rate : rates) if (rate == baud) return true;
    return false;
  }

  void start(int id, uint32_t now, uint32_t baud) {
    if (!ready_ || active_) return;
    id_ = id;
    register_index_ = 0;
    firmware_version_ = 0;
    discovery_pass_ = 0;
    requested_baud_ = baud;
    if (id == assign_second_id) {
      assignment_step_ = AssignmentStep::check_destination;
      destination_present_ = false;
      requested_baud_ = 57600;
    }
    if (id != BROADCAST_ID && requested_baud_) Serial3.begin(requested_baud_);
    if (id == BROADCAST_ID) {
      for (auto& pass : passes_) pass = PingReport{};
      scan_state_ = "running";
    }
    waiting_for_ping_ = false;
    power_on_at_ = now;
    active_ = true;
    digitalWrite(BDPIN_DXL_PWR_EN, HIGH);
  }

  void stop() {
    if (!active_) return;
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    if (id_ == BROADCAST_ID) {
      if (strcmp(scan_state_, "running") == 0) scan_state_ = "interrupted";
    }
    if (id_ == BROADCAST_ID || requested_baud_) Serial3.begin(port_->getBaudRate());
    active_ = false;
  }

  // A completed or failed inventory ends the controller's arm session.
  bool poll(uint32_t now) {
    if (!active_ || now - power_on_at_ < 1000) return false;
    if (id_ == BROADCAST_ID) return pollDiscovery(now);
    if (id_ == assign_second_id) return pollAssignment(now);
    const Register field = registers_[register_index_];
    uint8_t status = 0;
    uint8_t byte_value = 0;
    uint16_t value = 0;
    int result;
    if (field.width == 2) {
      result = packet_->read2ByteTxRx(port_, id_, field.address, &value, &status);
    } else {
      result = packet_->read1ByteTxRx(port_, id_, field.address, &byte_value, &status);
      value = byte_value;
    }
    if (result != COMM_SUCCESS || (status & 0x7f) ||
        (field.address == 0 && value != 1060)) {
      stop();
      host_serial().print("inventory error address=");
      host_serial().print(field.address);
      host_serial().print(" result=");
      host_serial().print(result);
      host_serial().print(" status=");
      host_serial().println(status);
      return true;
    }
    if (field.address == 6) firmware_version_ = value;
    host_serial().print("inventory id=");
    host_serial().print(id_);
    host_serial().print(" address=");
    host_serial().print(field.address);
    host_serial().print(" value=");
    host_serial().print(value);
    host_serial().print(" alert=");
    host_serial().println(bool(status & 0x80));

    ++register_index_;
    if (register_index_ == sizeof(registers_) / sizeof(registers_[0]) ||
        (registers_[register_index_].address == 60 && firmware_version_ < 45)) {
      stop();
      host_serial().println("inventory complete");
      return true;
    }
    return false;
  }

  void reportDiscovery() const {
    auto& out = host_serial();
    out.print("bus discovery="); out.println(scan_state_);
    for (const auto& p : passes_) {
      if (!p.baud) continue;
      out.print("ping baud="); out.print(p.baud);
      out.print(" tx_rc="); out.print(p.tx_result);
      out.print(" enable="); out.print(p.power_enabled);
      out.print(" input_V="); out.print(p.input_volts);
      out.print(" dir_after_tx="); out.println(p.direction_after_tx);
      out.print("rx queued_peak="); out.print(p.peak_bytes);
      out.print(" first_byte="); out.print(p.first_byte);
      out.print(" attempts="); out.print(p.attempts);
      if (p.attempts) { out.print(" last_rc="); out.print(p.rx_result); }
      out.print(" invalid="); out.print(p.invalid);
      out.print(" found="); out.println(p.found);
      if (p.found) {
        out.print("motor id="); out.print(p.id);
        out.print(" model="); out.print(p.model);
        out.print(" firmware="); out.print(p.firmware);
        out.print(" status="); out.println(p.status);
      }
    }
  }

 private:
  enum class AssignmentStep { check_destination, check_source, check_torque, write_id,
                              verify_model, verify_id, verify_old_absent };
  AssignmentStep assignment_step_ = AssignmentStep::check_destination;
  bool destination_present_ = false;
  uint32_t id_write_at_ = 0;

  bool assignmentError(const char* reason, int result, uint8_t status) {
    stop();
    auto& out = host_serial();
    out.print("assignment error "); out.print(reason);
    out.print(" result="); out.print(result);
    out.print(" status="); out.println(status);
    return true;
  }

  // One transaction per loop, so D8, SW1 and the host watchdog are serviced
  // between checks. Only an isolated XL430 with torque off may receive a write.
  bool pollAssignment(uint32_t now) {
    uint16_t model = 0;
    uint8_t value = 0, status = 0;
    int result;
    switch (assignment_step_) {
      case AssignmentStep::check_destination:
        result = packet_->ping(port_, 2, &model, &status);
        destination_present_ = result == COMM_SUCCESS;
        if ((destination_present_ && (model != 1060 || status)) ||
            (!destination_present_ && result != COMM_RX_TIMEOUT))
          return assignmentError("target probe", result, status);
        assignment_step_ = AssignmentStep::check_source;
        break;
      case AssignmentStep::check_source:
        result = packet_->ping(port_, 1, &model, &status);
        if (destination_present_) {
          if (result != COMM_RX_TIMEOUT) return assignmentError("ID 2 occupied", result, status);
          host_serial().println("assignment ID 2 already responds; verifying");
          assignment_step_ = AssignmentStep::verify_id;
        } else {
          if (result != COMM_SUCCESS || status || model != 1060)
            return assignmentError("expected XL430 at ID 1", result, status);
          assignment_step_ = AssignmentStep::check_torque;
        }
        break;
      case AssignmentStep::check_torque:
        result = packet_->read1ByteTxRx(port_, 1, 64, &value, &status);
        if (result != COMM_SUCCESS || status || value != 0)
          return assignmentError("torque-off check", result, status);
        assignment_step_ = AssignmentStep::write_id;
        break;
      case AssignmentStep::write_id:
        result = packet_->write1ByteTxOnly(port_, 1, 7, 2);
        if (result != COMM_SUCCESS) return assignmentError("write ID; verify bus", result, 0);
        host_serial().println("assignment sent ID 1 to ID 2 at 57600");
        id_write_at_ = now;
        assignment_step_ = AssignmentStep::verify_model;
        break;
      case AssignmentStep::verify_model:
        if (now - id_write_at_ < 100) break;
        result = packet_->ping(port_, 2, &model, &status);
        if (result != COMM_SUCCESS || status || model != 1060)
          return assignmentError("new ID model check", result, status);
        assignment_step_ = AssignmentStep::verify_id;
        break;
      case AssignmentStep::verify_id:
        result = packet_->read1ByteTxRx(port_, 2, 7, &value, &status);
        if (result != COMM_SUCCESS || status || value != 2)
          return assignmentError("ID register readback", result, status);
        assignment_step_ = AssignmentStep::verify_old_absent;
        break;
      case AssignmentStep::verify_old_absent:
        result = packet_->ping(port_, 1, &model, &status);
        if (result != COMM_RX_TIMEOUT) return assignmentError("old ID check", result, status);
        stop();
        host_serial().println("assignment verified model=1060 id=2 baud=57600");
        host_serial().println("assignment complete");
        return true;
    }
    return false;
  }
  struct PingReport {
    uint32_t baud = 0;
    int tx_result = 0, rx_result = 0, peak_bytes = 0, first_byte = -1;
    uint32_t attempts = 0, invalid = 0, found = 0;
    float input_volts = 0;
    bool power_enabled = false, direction_after_tx = false;
    uint16_t model = 0;
    uint8_t id = 0, firmware = 0, status = 0;
  };
  PingReport passes_[2];
  const char* scan_state_ = "never_run";
  uint32_t requested_baud_ = 0;

  bool pollDiscovery(uint32_t now) {
    uint32_t baud = requested_baud_;
    if (!baud) baud = discovery_pass_ == 0 ? 57600 : 1000000;
    PingReport& pass = passes_[discovery_pass_];
    if (!waiting_for_ping_) {
      // The Arduino SDK's setBaudRate sleeps for 100 ms. Configure its
      // underlying OpenCR UART directly and use an explicit RX timeout below.
      Serial3.begin(baud);
      found_at_rate_ = false;
      uint8_t ping[10] = {0, 0, 0, 0, BROADCAST_ID, 3, 0, INST_PING};
      const int result = packet_->txRxPacket(port_, ping, nullptr);
      pass.baud = baud;
      pass.tx_result = result;
      pass.direction_after_tx = (GPIOC->IDR >> 9) & 1;
      pass.power_enabled = digitalRead(BDPIN_DXL_PWR_EN);
      pass.input_volts = getPowerInVoltage();
      host_serial().print("discovery baud=");
      host_serial().println(baud);
      if (result != COMM_SUCCESS) {
        scan_state_ = "tx_error";
        stop();
        host_serial().println("discovery error transmit");
        return true;
      }
      waiting_for_ping_ = true;
      ping_sent_at_ = now;
      return false;
    }

    const int available = port_->getBytesAvailable();
    if (available > pass.peak_bytes) pass.peak_bytes = available;
    if (available && pass.first_byte < 0) pass.first_byte = Serial3.peek();
    if (available >= 14) {
      // SDK 1.5.3 accepts a length field up to 1024 plus seven header bytes.
      // Let it validate the status header, byte stuffing and CRC.
      static uint8_t response[1024 + 7];
      port_->setPacketTimeout(2.0);
      const int result = packet_->rxPacket(port_, response);
      ++pass.attempts;
      pass.rx_result = result;
      if (result == COMM_SUCCESS && response[4] <= 252 &&
          response[5] == 7 && response[6] == 0 && response[7] == 0x55) {
        found_at_rate_ = true;
        ++pass.found;
        pass.id = response[4];
        pass.model = DXL_MAKEWORD(response[9], response[10]);
        pass.firmware = response[11];
        pass.status = response[8];
        host_serial().print("discovery found baud=");
        host_serial().print(baud);
        host_serial().print(" id=");
        host_serial().print(response[4]);
        host_serial().print(" model=");
        host_serial().print(DXL_MAKEWORD(response[9], response[10]));
        host_serial().print(" firmware=");
        host_serial().print(response[11]);
        host_serial().print(" status=");
        host_serial().println(response[8]);
      } else {
        ++pass.invalid;
        host_serial().println("discovery invalid ping response");
      }
    }
    if (now - ping_sent_at_ < 2000) return false;
    if (!found_at_rate_) host_serial().println("discovery no valid reply at this rate");
    waiting_for_ping_ = false;
    if (!requested_baud_ && ++discovery_pass_ < 2) return false;
    scan_state_ = "complete";
    stop();
    host_serial().println("discovery complete");
    return true;
  }

  uint8_t discovery_pass_ = 0;
  bool waiting_for_ping_ = false;
  bool found_at_rate_ = false;
  uint32_t ping_sent_at_ = 0;
  struct Register { uint8_t address; uint8_t width; };
  const Register registers_[16] = {
      {0, 2}, {6, 1}, {7, 1}, {8, 1}, {10, 1}, {11, 1}, {13, 1},
      {31, 1}, {32, 2}, {34, 2}, {64, 1}, {70, 1}, {98, 1}, {144, 2}, {146, 1}, {60, 1},
  };
  dynamixel::PortHandler* port_ = nullptr;
  dynamixel::PacketHandler* packet_ = nullptr;
  bool ready_ = false;
  bool active_ = false;
  uint32_t power_on_at_ = 0;
  int id_ = 0;
  uint8_t register_index_ = 0;
  uint8_t firmware_version_ = 0;
};
