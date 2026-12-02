import time
from machine import Pin, I2C
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)
A = 0x5A
i2c.writeto(A, bytes([0x80, 0x63]))   # ソフトリセット
time.sleep_ms(100)
i2c.writeto(A, bytes([0x5E, 0x00]))   # Stop
i2c.writeto(A, bytes([0x5E, 0x8F]))   # Run(基準値を初期化)
time.sleep_ms(1000)
print("最初の10行は手を離す。合図が出たら「レ」だけ触れる")
for s in range(20):
    if s == 10:
        print("--- ここから レ(電極2)に触れる ---")
    row = []
    for n in range(4):
        try:
            d = i2c.readfrom_mem(A, 0x04 + 2 * n, 2)
            filt = d[0] | (d[1] << 8)
            base = i2c.readfrom_mem(A, 0x1E + n, 1)[0] << 2
            row.append(f"e{n}: {filt:3d}/{base:3d} 差{base - filt:4d}")
        except OSError as e:
            print("I2Cエラー:", e)
    print("  ".join(row))
    time.sleep_ms(500)
