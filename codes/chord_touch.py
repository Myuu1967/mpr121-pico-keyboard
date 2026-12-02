from machine import Pin, PWM, I2C
import time

NOTES = {
    0: 262, 1: 277, 2: 294, 3: 311, 4: 330, 5: 349,
    6: 370, 7: 392, 8: 415, 9: 440, 10: 466, 11: 494,
}

# --- 和音設定 ---
ARP_US = 10000      # 1音あたりの発音時間(マイクロ秒)。短いほど和音っぽく、長いとアルペジオ風
MAX_VOICES = 2     # 同時に鳴らす最大音数(多いと1音あたりの時間が減って濁る)
DUTY = 5000

I2C_ADDR = 0x5A
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=400000)

def write_reg(reg, val):
    i2c.writeto(I2C_ADDR, bytes([reg, val]))

def read_touch():
    try:
        data = i2c.readfrom_mem(I2C_ADDR, 0x00, 2)
        return (data[0] | (data[1] << 8)) & 0x0FFF  # bit12(近接)を除外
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

speaker_pwm = PWM(Pin(15, Pin.OUT))
speaker_pwm.duty_u16(0)

prev_touched = 0
active = []          # 押されている電極番号(押した順)
idx = 0              # 現在発音中の active 内インデックス
last_step = time.ticks_us()

while True:
    touched = read_touch()
    if touched is None:
        time.sleep_ms(1)
        continue

    if touched != prev_touched:
        for i in range(12):
            bit = (touched >> i) & 1
            prev_bit = (prev_touched >> i) & 1
            if bit and not prev_bit:
                print(f"電極{i}: タッチ")
                active.append(i)
            elif not bit and prev_bit:
                print(f"電極{i}: リリース")
                if i in active:
                    active.remove(i)
        # 最新の MAX_VOICES 個だけ使う
        if len(active) > MAX_VOICES:
            active = active[-MAX_VOICES:]
        prev_touched = touched

        if not active:
            speaker_pwm.duty_u16(0)
        elif len(active) == 1:
            # 単音は固定で鳴らす(アルペジオ切替なし)
            speaker_pwm.freq(NOTES[active[0]])
            speaker_pwm.duty_u16(DUTY)

    # 2音以上のときだけ高速で音を切り替えて和音風にする
    if len(active) >= 2:
        now = time.ticks_us()
        if time.ticks_diff(now, last_step) >= ARP_US:
            last_step = now
            idx = (idx + 1) % len(active)
            speaker_pwm.freq(NOTES[active[idx]])
            speaker_pwm.duty_u16(DUTY)

    time.sleep_us(500)