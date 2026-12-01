#pragma once

#include <Arduino.h>

#include "host_serial.h"

// OpenCR's Arduino macros collide with the C++ headers used by the SDK.
#undef min
#undef max
#include <DynamixelSDK.h>

// This bench endpoint sends only addressed READ packets. The motor rail is
// powered for one inventory request after the controller is explicitly armed.
class MotorInventory {
 public:
  void begin() {
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    pinMode(BDPIN_DXL_PWR_EN, OUTPUT);
    port_ = dynamixel::PortHandler::getPortHandler("");
    packet_ = dynamixel::PacketHandler::getPacketHandler(2.0);
    ready_ = port_->setBaudRate(1000000);
  }

  bool supported() const { return ready_; }

  void start(uint8_t id, uint32_t now) {
    if (!ready_ || active_) return;
    id_ = id;
    register_index_ = 0;
    firmware_version_ = 0;
    power_on_at_ = now;
    active_ = true;
    digitalWrite(BDPIN_DXL_PWR_EN, HIGH);
  }

  void stop() {
    if (!active_) return;
    digitalWrite(BDPIN_DXL_PWR_EN, LOW);
    active_ = false;
  }

  // A completed or failed inventory ends the controller's arm session.
  bool poll(uint32_t now) {
    if (!active_ || now - power_on_at_ < 1000) return false;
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

 private:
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
  uint8_t id_ = 0;
  uint8_t register_index_ = 0;
  uint8_t firmware_version_ = 0;
};
