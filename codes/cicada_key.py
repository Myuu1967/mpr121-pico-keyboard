from machine import Pin, PWM, I2C
import time

# 電極0=ヒグラシ / 1=ミンミンゼミ / 2=アブラゼミ / 3=ツクツクボウシ
# キーを押している間、その鳴き声を繰り返します。離すと余韻を残して止まります。

TONE_DUTY = 32000       # 1ボイスあたりの音量(最大32768)
NOISE_MAX = 30000      # ノイズの最大デューティ
NOISE_CARRIER = 40000  # ノイズ用PWMの搬送周波数
STEP_US = 2000         # 音の更新間隔(マイクロ秒)
ATTACK_MS = 20
RELEASE_MS = 250

# 0~2番ボイス=トーン(少しずらして重ね、ざらついた音にする)、3番ボイス=ノイズ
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
# 時刻順・重なりなしで並べる。最後の戻り値は1フレーズの全長(無音の間を含む)

def build_higurashi():
    # カナカナカナ…: 高低2つの短い音を繰り返し、少しずつ遅くなって消える
    segs = []
    t = 0
    N = 14
    for n in range(N):
        p = 130 + n * 7
        a = min(min(1.0, 0.45 + 0.14 * n), 0.4 + 0.2 * (N - 1 - n))
        segs.append((t, 42, 5400, 5000, a, 0.0, 0, 0.2, 0.3))            # カ
        segs.append((t + 55, 55, 4600, 4100, a * 0.9, 0.0, 0, 0.2, 0.3))  # ナ
        t += p
    t += 2600
    return segs, t, (1.0, 1.01, 0.99)

def build_minmin():
    # ミーーン ミンミンミンミンミン ミーー
    segs = [
        (0, 550, 3500, 3900, 1.0, 0.04, 14, 0.5, 0.0),
        (550, 750, 3900, 3500, 1.0, 0.04, 14, 0.0, 0.4),
    ]
    t = 1450
    for j in range(5):
        segs.append((t, 170, 4000, 3500, 1.0, 0.04, 14, 0.2, 0.45))
        t += 215
    segs.append((t, 600, 3900, 3200, 0.9, 0.04, 14, 0.2, 0.6))
    t += 600 + 1800
    return segs, t, (1.0, 1.012, 0.992)

def build_abura():
    # ジリジリジリ…ジーーー: 前半は細かく途切れるざらざら、後半は連続した音
    segs = [
        (0, 900, 5400, 5500, 0.7, 0.35, 28, 0.3, 0.0),
        (900, 1500, 5500, 5300, 1.0, 0.5, 0, 0.0, 0.3),
    ]
    t = 2400 + 900
    return segs, t, (1.0, 1.03, 0.97)

def build_tsuku():
    # オーシ ツクツク ×4 → ツクツクツク… → ウィーヨー ×3
    segs = []
    t = 0
    for rep in range(4):
        segs.append((t, 230, 3300, 3600, 0.9, 0.05, 0, 0.25, 0.3))   # オー
        t += 250
        segs.append((t, 70, 4600, 4300, 0.9, 0.05, 0, 0.2, 0.4))     # シ
        t += 130
        for j in range(4):                                           # ツクツク
            f = 4800 if j % 2 == 0 else 4300
            segs.append((t, 38, f, f - 300, 1.0, 0.15, 0, 0.2, 0.4))
            t += 62
        t += 110
    t += 40
    for j in range(14):                                              # ツクツクツク…
        f = 4800 if j % 2 == 0 else 4300
        segs.append((t, 34, f, f - 300, 1.0, 0.15, 0, 0.2, 0.4))
        t += 56
    t += 150
    for j in range(3):                                               # ウィーヨー
        segs.append((t, 300, 3000, 4500, 0.9, 0.05, 0, 0.2, 0.1))
        t += 300
        segs.append((t, 340, 4500, 3200, 0.9, 0.05, 0, 0.1, 0.35))
        t += 340 + 130
    t += 2800
    return segs, t, (1.0, 1.012, 0.99)

PHRASES = {
    0: ("ヒグラシ", build_higurashi()),
    1: ("ミンミンゼミ", build_minmin()),
    2: ("アブラゼミ", build_abura()),
    3: ("ツクツクボウシ", build_tsuku()),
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

import random
getbits = random.getrandbits

# ---- 状態 ----
held = False
active_key = None
segs = []
n = 0
L = 1
ratios = (1.0, 1.0, 1.0)
start = time.ticks_us()
idx = 0
last_t = 0
env = 0.0
noise_max = 0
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
                        name, (segs, L, ratios) = PHRASES[i]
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
            duty = int(TONE_DUTY * amp)
            for k in range(3):
                voices[k].freq(int(f * ratios[k]))
                voices[k].duty_u16(duty)
        else:
            for k in range(3):
                voices[k].duty_u16(0)

        noise_max = int(NOISE_MAX * nz)
        if noise_max == 0:
            noise.duty_u16(0)

    # --- ノイズ生成: 更新の合間にデューティをランダムに書き換え続ける ---
    if noise_max:
        noise.duty_u16((getbits(8) * noise_max) >> 8)