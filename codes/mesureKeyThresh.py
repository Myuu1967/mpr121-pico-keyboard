import time
from machine import Pin, I2C
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)
A = 0x5A
i2c.writeto(A, bytes([0x5E, 0x8F]))   # 計測を開始
time.sleep_ms(500)
while True:
    out = []
    for n in range(4):
        try:
            d = i2c.readfrom_mem(A, 0x04 + 2 * n, 2)   # 電極nの測定値(フィルタ後)
            filt = d[0] | (d[1] << 8)
            base = i2c.readfrom_mem(A, 0x1E + n, 1)[0] << 2
            out.append((n, filt, base, base - filt))
        except OSError as e:
            print("I2Cエラー:", e)
    print(out)
    time.sleep_ms(200)
    
