# Raspberry Pi 4 GPIO Pinout

```
                    ┌─────────────────────────────────────┐
                    │  Raspberry Pi 4 GPIO Header         │
                    │  (USB ports facing DOWN)            │
                    └─────────────────────────────────────┘

        LEFT ROW (odd pins)              RIGHT ROW (even pins)
        ───────────────────              ────────────────────

        Pin 1  [3.3V POWER]  ●──┬──●  [5V POWER]    Pin 2
                                │
        Pin 3  [GPIO 2/SDA1] ●──┼──●  [5V POWER]    Pin 4
                                │
        Pin 5  [GPIO 3/SCL1] ●──┼──●  [GND]         Pin 6
                                │
        Pin 7  [GPIO 4]      ●──┼──●  [GPIO 14/TX]  Pin 8
                                │
        Pin 9  [GND]         ●──┼──●  [GPIO 15/RX]  Pin 10
                                │
        Pin 11 [GPIO 17]     ●──┼──●  [GPIO 18]     Pin 12
                                │
        Pin 13 [GPIO 27]     ●──┼──●  [GND]         Pin 14
                                │
        Pin 15 [GPIO 22]     ●──┼──●  [GPIO 23]     Pin 16
                                │
        Pin 17 [3.3V POWER]  ●──┼──●  [GPIO 24]     Pin 18
                                │
        Pin 19 [GPIO 10/MOSI]●──┼──●  [GND]         Pin 20
                                │
        Pin 21 [GPIO 9/MISO] ●──┼──●  [GPIO 25]     Pin 22
                                │
        Pin 23 [GPIO 11/SCLK]●──┼──●  [GPIO 8/CE0]  Pin 24
                                │
        Pin 25 [GND]         ●──┼──●  [GPIO 7/CE1]  Pin 26
                                │
        Pin 27 [GPIO 0/ID_SD]●──┼──●  [GPIO 1/ID_SC]Pin 28
                                │
        Pin 29 [GPIO 5]      ●──┼──●  [GND]         Pin 30
                                │
        Pin 31 [GPIO 6]      ●──┼──●  [GPIO 12]     Pin 32
                                │
        Pin 33 [GPIO 13]     ●──┼──●  [GND]         Pin 34
                                │
        Pin 35 [GPIO 19]     ●──┼──●  [GPIO 16]     Pin 36
                                │
        Pin 37 [GPIO 26]     ●──┼──●  [GPIO 20]     Pin 38
                                │
        Pin 39 [GND]         ●──┴──●  [GPIO 21]     Pin 40

                         (toward USB ports)
```

---

# TWO ULTRASONIC SENSORS (LEFT + RIGHT)

```
    ╔═══════════════════════════════════════════════════════════════╗
    ║                        [COOLING FANS]                         ║
    ╚═══════════════════════════════════════════════════════════════╝
                                   │
      LEFT ROW                     │                      RIGHT ROW
                                   │
                                   │
 🔴 LEFT VCC ━━►  Pin 1  ●         │           ●  Pin 2
                                   │
                  Pin 3  ●         │  [FAN] ━━►●  Pin 4  (5V)
                                   │
                  Pin 5  ●         │  [FAN] ━━►●  Pin 6  (GND)
                                   │
                  Pin 7  ●         │           ●  Pin 8
                                   │
 ⚫ LEFT GND ━━►  Pin 9  ●         │           ●  Pin 10
                                   │
 🟡 LEFT TRIG ━►  Pin 11 ●         │           ●  Pin 12
                                   │
 🟢 LEFT ECHO ━►  Pin 13 ●         │  ◄━━━━━━━━●  Pin 14  ◄━ ⚫ RIGHT GND
                                   │
                  Pin 15 ●         │  ◄━━━━━━━━●  Pin 16  ◄━ 🟡 RIGHT TRIG
                                   │
 🔴 RIGHT VCC ━►  Pin 17 ●         │  ◄━━━━━━━━●  Pin 18  ◄━ 🟢 RIGHT ECHO
                                   │
                       ⋮           │           ⋮
                                   │
                                   ▼
                            [USB PORTS]
```

---

## LEFT Sensor (already connected ✓)

| Wire | Sensor Pin | Pi Pin # | GPIO | Location |
|------|------------|----------|------|----------|
| 🔴 RED | VCC | **Pin 1** | 3.3V | Top-left corner |
| ⚫ BLACK | GND | **Pin 9** | GND | 5th down, left row |
| 🟡 YELLOW | TRIG | **Pin 11** | GPIO 17 | 6th down, left row |
| 🟢 GREEN | ECHO | **Pin 13** | GPIO 27 | 7th down, left row |

---

## RIGHT Sensor (plug in when you have it)

| Wire | Sensor Pin | Pi Pin # | GPIO | Location |
|------|------------|----------|------|----------|
| 🔴 RED | VCC | **Pin 17** | 3.3V | 9th down, left row |
| ⚫ BLACK | GND | **Pin 14** | GND | 7th down, right row |
| 🟡 YELLOW | TRIG | **Pin 16** | GPIO 23 | 8th down, right row |
| 🟢 GREEN | ECHO | **Pin 18** | GPIO 24 | 9th down, right row |

---

## Summary Table

| Sensor | VCC | GND | TRIG | ECHO |
|--------|-----|-----|------|------|
| **LEFT** | Pin 1 (3.3V) | Pin 9 | Pin 11 (GPIO 17) | Pin 13 (GPIO 27) |
| **RIGHT** | Pin 17 (3.3V) | Pin 14 | Pin 16 (GPIO 23) | Pin 18 (GPIO 24) |

---

## Fan Wires (Already Connected)
- Pin 4 (5V) → Fan power
- Pin 6 (GND) → Fan ground
