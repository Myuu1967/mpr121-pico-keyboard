from machine import Pin, I2C
import time

# I2C0: GP20=SDA, GP21=SCL（ver2_Output の J6）
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)

print("I2Cスキャン開始...")
time.sleep(0.5)

devices = i2c.scan()

if devices:
    print(f"見つかったデバイス数: {len(devices)}")
    for d in devices:
        print(f"  アドレス: 0x{d:02X} (10進: {d})")
else:
    print("デバイスが見つかりませんでした")
    