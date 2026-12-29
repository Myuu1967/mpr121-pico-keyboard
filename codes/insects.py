from machine import Pin, PWM, I2C
import time
import random

# 電極0=スズムシ / 1=エンマコオロギ / 2=マツムシ / 3=クツワムシ
# キーを押している間、その鳴き声を繰り返します。離すと余韻を残して止まります。

TONE_DUTY = 32000
NOISE_MAX = 30000
NOISE_CARRIER = 40000
STEP_US = 2000
ATTACK_MS = 20
RELEASE_MS = 250

# 0~2番ボイス=トーン、3番ボイス=ノイズ(4本とも別スライスのピンにする)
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

# ---- 鳴き声の定義 ----
# セグメント = (開始ms, 長さms, 開始Hz, 終了Hz, 音量, ノイズ量, AM周期ms(0=なし), 立上り比率, 減衰比率)
# 戻り値 = (セグメント列, 1フレーズの全長ms, 3ボイスの周波数比, 音量ゲイン)

def build_suzumushi():
    # リーン リーン リーン…: 澄んだ高い音を長めに5回
    segs = []
    t = 0
    for j in range(5):
        segs.append((t, 430, 4900, 5000, 1.0, 0.0, 0, 0.25, 0.45))
        t += 800
    t += 1800
    return segs, t, (1.0, 1.004, 0.996), 1.0

def build_enma():
    # コロコロコロ リーー: 細かい3連を3グループ、最後に長く伸ばす
    segs = []
    t = 0
    for g in range(3):
        for j in range(3):
            segs.append((t, 50, 3500, 3700, 1.0, 0.03, 0, 0.2, 0.4))
            t += 75
        t += 120
    segs.append((t, 650, 3800, 3700, 0.95, 0.0, 0, 0.2, 0.5))
    t += 650 + 2000
    return segs, t, (1.0, 1.01, 0.99), 1.0

def build_matsumushi():
    # チン チロ リン: 3つの音を繰り返す
    segs = []
    t = 0
    for rep in range(3):
        segs.append((t, 160, 4200, 4100, 1.0, 0.0, 0, 0.1, 0.5))        # チン
        t += 270
        segs.append((t, 45, 3600, 3400, 0.9, 0.0, 0, 0.15, 0.4))        # チ
        segs.append((t + 65, 45, 3300, 3100, 0.9, 0.0, 0, 0.15, 0.4))   # ロ
        t += 190
        segs.append((t, 320, 4300, 4300, 1.0, 0.0, 0, 0.1, 0.6))        # リン
        t += 320 + 580
    t += 1800
    return segs, t, (1.0, 1.006, 0.994), 1.0

def build_kutsuwa():
    # ガチャガチャ…: ノイズ主体のざらざらした連続音
    segs = []
    t = 0
    for rep in range(3):
        segs.append((t, 1200, 3000, 2800, 0.7, 0.9, 90, 0.1, 0.2))
        t += 1200 + 250
    t += 1500
    return segs, t, (1.0, 1.04, 0.96), 1.2

PHRASES = {
    0: ("スズムシ", build_suzumushi()),
    1: ("エンマコオロギ", build_enma()),
    2: ("マツムシ", build_matsumushi()),
    3: ("クツワムシ", build_kutsuwa()),
}

# ---- 初期化 ----
mpr121_init()
print("MPR121 初期化完了")

voices = []
for p in VOICE_PINS:
    pwm = PWM(Pin(p, Pin.OUT))
    pwm.freq(4000)
    pwm.duty_u16(0)
    voices.append(pwm)
noise = voices[3]
noise.freq(NOISE_CARRIER)
getbits = random.getrandbits

# ---- 状態 ----
held = False
active_key = None
segs = []
n = 0
L = 1
ratios = (1.0, 1.0, 1.0)
gain = 1.0
start = time.ticks_us()
idx = 0
last_t = 0
env = 0.0
noise_max = 0
last_f = [0, 0, 0]
prev_touched = 0
step = 0
last_step = time.ticks_us()
ATT_STEP = STEP_US / 1000 / ATTACK_MS
REL_STEP = STEP_US / 1000 / RELEASE_MS

while True:
    now = time.ticks_us()
    if time.ticks_diff(now, last_step) >= STEP_US:
        last_step = now
        step += 1

        # --- タッチ読み取り(10msごと) ---
        if step % 5 == 0:
            touched = read_touch()
            if touched is not None and touched != prev_touched:
                for i in range(12):
                    bit = (touched >> i) & 1
                    prev_bit = (prev_touched >> i) & 1
                    if bit and not prev_bit and i in PHRASES:
                        name, (segs, L, ratios, gain) = PHRASES[i]
                        print(f"電極{i}: {name}")
                        n = len(segs)
                        active_key = i
                        start = now
                        idx = 0
                        last_t = 0
                        held = True
                    elif not bit and prev_bit and i == active_key:
                        print(f"電極{i}: リリース")
                        held = False
                prev_touched = touched

        # --- エンベロープ ---
        if held:
            env = min(1.0, env + ATT_STEP)
        else:
            env = max(0.0, env - REL_STEP)

        amp = 0.0
        nz = 0.0
        f = 0
        if env > 0.0 and n:
            el = time.ticks_diff(now, start) // 1000
            if el >= L:
                start = time.ticks_add(start, (el // L) * L * 1000)
                el = el % L
            t_ms = el
            if t_ms < last_t:
                idx = 0
            last_t = t_ms
            while idx < n and segs[idx][0] + segs[idx][1] <= t_ms:
                idx += 1
            if idx < n and segs[idx][0] <= t_ms:
                t0, dur, f0, f1, a, nzv, am, atk, dec = segs[idx]
                u = (t_ms - t0) / dur
                f = f0 + (f1 - f0) * u
                e = 1.0
                if atk and u < atk:
                    e = u / atk
                if dec and u > 1 - dec:
                    e = min(e, (1 - u) / dec)
                if am and ((t_ms - t0) % am) >= am // 2:
                    e *= 0.35
                amp = a * e * env
                nz = nzv * amp

        if amp > 0.0:
            duty = min(32768, int(TONE_DUTY * gain * amp))
            for k in range(3):
                fi = int(f * ratios[k])
                if fi != last_f[k]:
                    voices[k].freq(fi)
                    last_f[k] = fi
                voices[k].duty_u16(duty)
        else:
            for k in range(3):
                voices[k].duty_u16(0)

        noise_max = int(NOISE_MAX * nz)
        if noise_max == 0:
            noise.duty_u16(0)

    # --- ノイズ生成 ---
    if noise_max:
        noise.duty_u16((getbits(8) * noise_max) >> 8)