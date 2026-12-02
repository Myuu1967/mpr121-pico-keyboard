from machine import Pin, PWM, I2C
import time

NOTES = {
    0: 262, 1: 277, 2: 294, 3: 311, 4: 330, 5: 349,
    6: 370, 7: 392, 8: 415, 9: 440, 10: 466, 11: 494,
}

# 各ボイスは別々のPWMスライスにする必要がある(同じスライスだと周波数が共通になる)
# ver2_Output でスピーカーにつながっているのは GP15・14・13・12 だが、
# スライスは 7(GP14/15) と 6(GP12/13) の2つだけなので、別々の音程は2音まで
VOICE_PINS = [15, 13]
DUTY = 20000   # 約30%。音量はここと抵抗値で調整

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

voice_of = {}   # 電極番号 -> ボイス番号
order = []      # 押された順(古い音を奪うため)

def free_voice():
    used = set(voice_of.values())
    for v in range(len(voices)):
        if v not in used:
            return v
    # 空きがなければ一番古い音を止めて奪う
    old = order.pop(0)
    v = voice_of.pop(old)
    return v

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
                print(f"電極{i}: タッチ")
                v = free_voice()
                voice_of[i] = v
                order.append(i)
                voices[v].freq(NOTES[i])
                voices[v].duty_u16(DUTY)
            elif not bit and prev_bit:
                print(f"電極{i}: リリース")
                if i in voice_of:
                    voices[voice_of.pop(i)].duty_u16(0)
                    order.remove(i)
        prev_touched = touched
    time.sleep_ms(5)