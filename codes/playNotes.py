from machine import Pin, PWM, I2C
import time

# 各電極に音階を割り当てる例(ド~シ、12音階なら半音刻みでも可)
NOTES = {
    0: 262,   # ド   C4
    1: 277,   # ド#  C#4
    2: 294,   # レ   D4
    3: 311,   # レ#  D#4
    4: 330,   # ミ   E4
    5: 349,   # ファ F4
    6: 370,   # ファ# F#4
    7: 392,   # ソ   G4
    8: 415,   # ソ#  G#4
    9: 440,   # ラ   A4
    10: 466,  # ラ#  A#4
    11: 494,  # シ   B4
}

I2C_ADDR = 0x5A
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)

def write_reg(reg, val):
    i2c.writeto(I2C_ADDR, bytes([reg, val]))

def read_touch():
    try:
        data = i2c.readfrom_mem(I2C_ADDR, 0x00, 2)
        return data[0] | (data[1] << 8)
    except OSError as e:
        print("I2Cエラー:", e)
        return None  # 前回値を維持させる

def read_deltas():
    # 各電極の「基準値 - 現在値」を返す(大きいほど強く触れている)
    try:
        filt = i2c.readfrom_mem(I2C_ADDR, 0x04, 24)
        base = i2c.readfrom_mem(I2C_ADDR, 0x1E, 12)
    except OSError:
        return None
    return [(base[n] << 2) - (filt[2*n] | (filt[2*n+1] << 8)) for n in range(12)]

def mpr121_init():
    # ソフトリセット
    write_reg(0x80, 0x63)
    time.sleep_ms(10)

    # Stopモードにする(設定変更前に必須)
    write_reg(0x5E, 0x00)

    # タッチ/リリース閾値(全12電極分、まとめて同じ値を設定)
    TOUCH_TH = 10
    RELEASE_TH = 4
    for i in range(12):
        write_reg(0x41 + i * 2, TOUCH_TH)    # E0TTH, E1TTH, ...
        write_reg(0x42 + i * 2, RELEASE_TH)  # E0RTH, E1RTH, ...

    # フィルタ関連はデフォルト値のままでOK(必要に応じて後で調整)

    # ECR: 12電極有効化 + Runモード開始
    write_reg(0x5E, 0x8F)

mpr121_init()
print("MPR121 初期化完了")

speaker_pwm = PWM(Pin(15, Pin.OUT))  # driveパラメータなしでOK
speaker_pwm.duty_u16(0)  # 最初は無音

prev_touched = 0
while True:
    touched = read_touch()  # 前回のMPR121読み取り関数

    if touched is None:
        time.sleep_ms(10)
        continue

    if touched != prev_touched:
        for i in range(12):
            bit = (touched >> i) & 1
            prev_bit = (prev_touched >> i) & 1
            if bit and not prev_bit:
                print(f"電極{i}: タッチ")
            elif not bit and prev_bit:
                print(f"電極{i}: リリース")

        time.sleep_ms(1)
        # 触れている電極のうち、変化量が一番大きいものを鳴らす
        deltas = read_deltas()
        best = None
        if deltas:
            best_d = 0
            for i in range(12):
                if (touched >> i) & 1 and deltas[i] > best_d:
                    best, best_d = i, deltas[i]

        if best is not None and best in NOTES:
            speaker_pwm.freq(NOTES[best])
            speaker_pwm.duty_u16(5000)
        else:
            speaker_pwm.duty_u16(0)
        prev_touched = touched

    time.sleep_ms(10)