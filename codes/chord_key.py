from machine import Pin, PWM, I2C
import time

# 各電極のルート音(Hz)
NOTES = {
    0: 262, 1: 277, 2: 294, 3: 311, 4: 330, 5: 349,
    6: 370, 7: 392, 8: 415, 9: 440, 10: 466, 11: 494,
}

# コードの構成(ルートからの半音数)
CHORDS = {
    "maj":  [0, 4, 7],
    "min":  [0, 3, 7],
    "dim":  [0, 3, 6],
    "7":    [0, 4, 7, 10],
    "maj7": [0, 4, 7, 11],
    "m7":   [0, 3, 7, 10],
}

# 各電極に割り当てるコード種類(0=ド ... 11=シ)。ここを書き換えて好みのコードに
# KEY_CHORD = {
#     0: "maj", 1: "maj", 2: "min", 3: "maj", 4: "min", 5: "maj",
#     6: "maj", 7: "maj", 8: "maj", 9: "min", 10: "maj", 11: "dim",
# }

# 全部メジャーにしたいときは:
KEY_CHORD = {i: "maj" for i in range(12)}

# 各ボイスは別々のPWMスライスにする必要がある(同じスライスだと周波数が共通になる)
# ver2_Output でスピーカーにつながっているのは GP15・14・13・12 だが、
# スライスは 7(GP14/15) と 6(GP12/13) の2つだけなので、別々の音程は2音まで
VOICE_PINS = [15, 13]
# → コードは構成音の先頭2つ(ルートと3度)だけが鳴る
DUTY = 20000

I2C_ADDR = 0x5A
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)

def write_reg(reg, val):
    i2c.writeto(I2C_ADDR, bytes([reg, val]))

def read_touch():
    try:
        data = i2c.readfrom_mem(I2C_ADDR, 0x00, 2)
        return (data[0] | (data[1] << 8)) & 0x0FFF
    except OSError as e:
        print("I2Cエラー:", e)
        return None

def mpr121_init():
    write_reg(0x80, 0x63)
    time.sleep_ms(10)
    write_reg(0x5E, 0x00)
    for i in range(12):
        write_reg(0x41 + i * 2, 12)
        write_reg(0x42 + i * 2, 6)
    write_reg(0x5E, 0x8F)

mpr121_init()
print("MPR121 初期化完了")

voices = []
for p in VOICE_PINS:
    pwm = PWM(Pin(p, Pin.OUT))
    pwm.freq(440)
    pwm.duty_u16(0)
    voices.append(pwm)

voice_of = {}   # 電極番号 -> 使用中のボイス番号リスト
order = []      # 押された順

def chord_freqs(key):
    root = NOTES[key]
    return [int(root * (2 ** (s / 12)) + 0.5) for s in CHORDS[KEY_CHORD[key]]]

def release_key(key):
    for v in voice_of.pop(key, []):
        voices[v].duty_u16(0)
    if key in order:
        order.remove(key)

def free_voices(n):
    used = set(v for vs in voice_of.values() for v in vs)
    free = [v for v in range(len(voices)) if v not in used]
    # 足りなければ古いキーの和音をまるごと止めて空ける
    while len(free) < n and order:
        old = order[0]
        free += voice_of[old]
        release_key(old)
    return free[:n]

prev_touched = 0
while True:
    touched = read_touch()
    if touched is None:
        time.sleep_ms(5)
        continue

    if touched != prev_touched:
        for i in range(12):
            bit = (touched >> i) & 1
            prev_bit = (prev_touched >> i) & 1
            if bit and not prev_bit:
                freqs = chord_freqs(i)
                print(f"電極{i}: {KEY_CHORD[i]} {freqs}")
                vs = free_voices(len(freqs))
                for v, f in zip(vs, freqs):
                    voices[v].freq(f)
                    voices[v].duty_u16(DUTY)
                voice_of[i] = vs
                order.append(i)
            elif not bit and prev_bit:
                print(f"電極{i}: リリース")
                release_key(i)
        prev_touched = touched
    time.sleep_ms(5)