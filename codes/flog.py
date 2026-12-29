from machine import Pin, PWM, I2C
import time
import random

# 電極0=アマガエル / 1=ウシガエル / 2=カジカガエル
# キーを押している間、その鳴き声を繰り返します。離すと余韻を残して止まります。

TONE_DUTY = 9000       # 1ボイスあたりの基本音量(最大32768)。ウシガエルは別途ゲインで大きくしている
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

def build_amagaeru():
    # クワッ クワッ クワッ…: 短い音を連打。2グループ鳴いて間をあける
    segs = []
    t = 0
    for j in range(9):
        segs.append((t, 48, 1900, 2300, 1.0, 0.12, 8, 0.15, 0.35))
        t += 105
    t += 500
    for j in range(6):
        segs.append((t, 48, 2000, 2400, 1.0, 0.12, 8, 0.15, 0.35))
        t += 100
    t += 1800
    return segs, t, (1.0, 1.03, 0.985), 1.0

def build_ushigaeru():
    # ブォーン…ブォーン…: 低い唸り声。音程は少し上がって下がる
    segs = []
    t = 0
    for dur, f0, fp, f1 in ((850, 170, 210, 150), (800, 175, 215, 150), (1000, 165, 220, 140)):
        d1 = int(dur * 0.35)
        d2 = dur - d1
        segs.append((t, d1, f0, fp, 1.0, 0.1, 10, 0.25, 0.0))
        segs.append((t + d1, d2, fp, f1, 1.0, 0.1, 10, 0.0, 0.3))
        t += dur + 650
    t += 1600
    return segs, t, (1.0, 2.01, 0.5), 3.0

def build_kajika():
    # ヒョロロロロ…: 澄んだ高い音が「ヒョ」と上がり、細かく震えながら下がる。3回繰り返す
    segs = []
    t = 0
    for rep in range(3):
        segs.append((t, 130, 2300, 3300, 0.8, 0.0, 0, 0.3, 0.2))     # ヒョ
        t += 150
        for j in range(8):                                           # ロロロロ
            f0 = 3200 - j * 70
            segs.append((t, 38, f0, f0 - 150, 0.9 - j * 0.06, 0.0, 0, 0.25, 0.3))
            t += 56
        t += 550
    t += 1500
    return segs, t, (1.0, 1.005, 0.995), 1.0

PHRASES = {
    0: ("アマガエル", build_amagaeru()),
    1: ("ウシガエル", build_ushigaeru()),
    2: ("カジカガエル", build_kajika()),
}

# ---- 初期化 ----
mpr121_init()
print("MPR121 初期化完了")

voices = []
for p in VOICE_PINS:
    pwm = PWM(Pin(p, Pin.OUT))
    pwm.freq(2000)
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
                if fi != last_f[k]:       # 同じ周波数なら書き換えない(余計なノイズを避ける)
                    voices[k].freq(fi)
                    last_f[k] = fi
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