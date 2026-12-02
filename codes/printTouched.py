from machine import Pin, I2C
import time

I2C_ADDR = 0x5A
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)

def write_reg(reg, val):
    i2c.writeto(I2C_ADDR, bytes([reg, val]))

def read_touch():
    data = i2c.readfrom_mem(I2C_ADDR, 0x00, 2)  # Touch Status 0x00,0x01
    return data[0] | (data[1] << 8)

def mpr121_init():
    # ソフトリセット
    write_reg(0x80, 0x63)
    time.sleep_ms(10)

    # Stopモードにする(設定変更前に必須)
    write_reg(0x5E, 0x00)

    # タッチ/リリース閾値(全12電極分、まとめて同じ値を設定)
    TOUCH_TH = 12
    RELEASE_TH = 6
    for i in range(12):
        write_reg(0x41 + i * 2, TOUCH_TH)    # E0TTH, E1TTH, ...
        write_reg(0x42 + i * 2, RELEASE_TH)  # E0RTH, E1RTH, ...

    # フィルタ関連はデフォルト値のままでOK(必要に応じて後で調整)

    # ECR: 12電極有効化 + Runモード開始
    write_reg(0x5E, 0x8F)

mpr121_init()
print("MPR121 初期化完了")

prev_touched = 0
while True:
    touched = read_touch()
    if touched != prev_touched:
        for i in range(12):
            bit = (touched >> i) & 1
            prev_bit = (prev_touched >> i) & 1
            if bit and not prev_bit:
                print(f"電極{i}: タッチ")
            elif not bit and prev_bit:
                print(f"電極{i}: リリース")
        prev_touched = touched
    time.sleep_ms(20)