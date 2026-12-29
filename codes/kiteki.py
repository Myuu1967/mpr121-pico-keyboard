from machine import Pin, PWM, I2C
import time
import random

# 電極0~9: 汽笛(音程はキーごと) / 電極10: シュー(蒸気の噴出) / 電極11: シュッシュッ(機関車の排気)
NOTES = {
    0: 262, 1: 277, 2: 294, 3: 311, 4: 330, 5: 349,
    6: 370, 7: 392, 8: 415, 9: 440,
}

# --- 汽笛 ---
WHISTLE_RATIOS = (1.0, 1.26, 1.5)  # 3音を重ねて汽笛らしい和音にする
WHISTLE_DUTY = 12000               # 1音あたりの音量
BEND = 0.04                        # 鳴り始めに4%高い音から落ち着く(吹き出し感)
BEND_MS = 150
BREATH = 0.12                      # 汽笛に混ぜる息のノイズ量

# --- ノイズ(蒸気) ---
NOISE_MAX = 65535                  # ノイズの最大デューティ(音量)
NOISE_CARRIER = 20000              # ノイズ用PWMの搬送周波数(可聴域より上)
CHUFF_MS = 220                     # シュッシュッの周期
CHUFF_BURST = 110                  # 1回のシュッの長さ

# --- エンベロープ ---
ATTACK_MS = 120
RELEASE_MS = 300
POLL_MS = 5

# 0~2番ボイス=汽笛、3番ボイス=ノイズ。4本とも別スライスのピンにする
VOICE_PINS = [15, 13, 11, 18]  # スライス 7・6・5・1。GP11 と GP18 は ver2_Output を改造してつないだ(GP14・GP12 の代わり)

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
noise = voices[3]
noise.freq(NOISE_CARRIER)

def mode_of(key):
    if key == 10:
        return "hiss"
    if key == 11:
        return "chuff"
    return "whistle"

getbits = random.getrandbits
ATT_STEP = POLL_MS / ATTACK_MS
REL_STEP = POLL_MS / RELEASE_MS

env = 0.0
held = False
current_key = None
mode = "whistle"
age = 0
last_f = [0, 0, 0]
noise_max = 0

prev_touched = 0
last_poll = time.ticks_ms()

while True:
    now = time.ticks_ms()
    if time.ticks_diff(now, last_poll) >= POLL_MS:
        last_poll = now

        # --- タッチ読み取り ---
        touched = read_touch()
        if touched is not None and touched != prev_touched:
            for i in range(12):
                bit = (touched >> i) & 1
                prev_bit = (prev_touched >> i) & 1
                if bit and not prev_bit:
                    print(f"電極{i}: タッチ ({mode_of(i)})")
                    current_key = i
                    mode = mode_of(i)
                    held = True
                    age = 0
                elif not bit and prev_bit and i == current_key:
                    print(f"電極{i}: リリース")
                    held = False
            prev_touched = touched

        # --- エンベロープ ---
        if held:
            env = min(1.0, env + ATT_STEP)
        else:
            env = max(0.0, env - REL_STEP)
        age += POLL_MS

        # --- 音の更新 ---
        if env == 0.0:
            for k in range(3):
                voices[k].duty_u16(0)
            noise_max = 0
            noise.duty_u16(0)
        elif mode == "whistle":
            if held:
                bend = 1 + BEND * max(0.0, 1 - age / BEND_MS)
            else:
                bend = 1 - 0.03 * (1 - env)   # 離すと少し音が下がる
            base = NOTES[current_key]
            duty = int(WHISTLE_DUTY * env)
            for k in range(3):
                f = int(base * WHISTLE_RATIOS[k] * bend)
                if f != last_f[k]:
                    voices[k].freq(f)
                    last_f[k] = f
                voices[k].duty_u16(duty)
            noise_max = int(NOISE_MAX * BREATH * env)
        else:
            for k in range(3):
                voices[k].duty_u16(0)
            if mode == "hiss":
                noise_max = int(NOISE_MAX * env)
            else:  # chuff
                ph = age % CHUFF_MS
                if ph < CHUFF_BURST:
                    c = 1 - ph / CHUFF_BURST
                    c = c * c
                else:
                    c = 0.0
                noise_max = int(NOISE_MAX * env * c)
            if noise_max == 0:
                noise.duty_u16(0)

    # --- ノイズ生成: ポーリングの合間にデューティをランダムに更新し続ける ---
    if noise_max:
        noise.duty_u16((getbits(8) * noise_max) >> 8)