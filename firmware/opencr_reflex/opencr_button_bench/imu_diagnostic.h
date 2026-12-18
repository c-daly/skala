#pragma once

#include <IMU.h>
#include "host_serial.h"

// Call only while disarmed: vendor sensor initialization contains delays.
// Raw counts deliberately avoid implying calibration or attitude accuracy.
class ImuDiagnostic {
 public:
  bool initialized() const { return ready_; }

  void report() {
    if (!attempted_) {
      attempted_ = true;
      ready_ = sensor_.begin();
    }
    if (!ready_) {
      host_serial().println("imu detected=0");
      return;
    }
    sensor_.acc_get_adc();
    sensor_.gyro_get_adc();
    host_serial().print("imu detected=1 acc_raw=");
    print_vector(sensor_.accRAW);
    host_serial().print(" gyro_raw=");
    print_vector(sensor_.gyroRAW);
    host_serial().println();
  }

 private:
  static void print_vector(const int16_t* values) {
    for (uint8_t axis = 0; axis < 3; ++axis) {
      if (axis) host_serial().print(',');
      host_serial().print(values[axis]);
    }
  }
  cIMUDevice sensor_;
  bool attempted_ = false;
  bool ready_ = false;
};
