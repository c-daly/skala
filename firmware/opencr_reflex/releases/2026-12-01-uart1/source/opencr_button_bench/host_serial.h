#pragma once

#include <Arduino.h>

// OpenCR Serial1 is USART6: Arduino D0/PC7 = RX, D1/PC6 = TX.
// USART3/Serial3 remains reserved for the DYNAMIXEL bus. The factory
// bootloader uses USART3 on different pins; move the host leads for runtime.
inline UARTClass& host_serial() { return Serial1; }

constexpr uint32_t host_baud = 115200;  // Runtime format: 8N1.
