from machine import Pin, PWM, I2C
import time

NOTES = {
    0: 262, 1: 277, 2: 294, 3: 311, 4: 330, 5: 349,
    6: 370, 7: 392, 8: 415, 9: 440, 10: 466, 11: 494,
}

# --- エコー設定 ---
DELAY_MS = 150     # エコーの間隔(ミリ秒)
DECAY = 0.6        # 1回ごとの音量の減衰率(0.5=急速に消える、0.8=長く残る)
BASE_DUTY = 30000  # 元の音の音量(duty 50%=32768 で矩形波の音量が最大)
# タップ数はボイス数と同じ(VOICE_PINSの本数)。元の音 + エコー(本数-1)回

# ver2_Output でスピーカーにつながっているのは GP15・14・13・12。
# GP14/15(スライス7)、GP12/13(スライス6)は同じスライスなので周波数が共通になるが、
# エコーは全部のタップが同じ音なので問題になりにくい
VOICE_PINS = [15, 14, 13, 12]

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

# ★追加: 各電極の「基準値 - 現在値」を返す(大きいほど強く触れている)
def read_deltas():
    try:
        filt = i2c.readfrom_mem(I2C_ADDR, 0x04, 24)
        base = i2c.readfrom_mem(I2C_ADDR, 0x1E, 12)
    except OSError:
        return None
    return [(base[n] << 2) - (filt[2*n] | (filt[2*n+1] << 8)) for n in range(12)]

def mpr121_init():
    write_reg(0x80, 0x63)
    time.sleep_ms(10)
    write_reg(0x5E, 0x00)
    for i in range(12):
        write_reg(0x41 + i * 2, 12)   # タッチ閾値(感度を上げるなら 10 など)
        write_reg(0x42 + i * 2, 6)    # リリース閾値(タッチ閾値の半分程度)
    write_reg(0x5E, 0x8F)

mpr121_init()
print("MPR121 初期化完了")

voices = []
for p in VOICE_PINS:
    pwm = PWM(Pin(p, Pin.OUT))
    pwm.freq(440)
    pwm.duty_u16(0)
    voices.append(pwm)

N = len(voices)
voice_note = [0] * N     # 各ボイスが今鳴らしている音のID
events = []              # (実行時刻ms, ボイス番号, "on"/"off", 音ID, 周波数, duty)
note_id = 0
current_key = None
current_id = 0

def schedule_on(key):
    global note_id
    note_id += 1
    now = time.ticks_ms()
    for k in range(N):
        duty = int(BASE_DUTY * (DECAY ** k))
        t = time.ticks_add(now, k * DELAY_MS)
        events.append((t, k, "on", note_id, NOTES[key], duty))
    return note_id

def schedule_off(nid):
    now = time.ticks_ms()
    for k in range(N):
        t = time.ticks_add(now, k * DELAY_MS)
        events.append((t, k, "off", nid, 0, 0))

def run_events():
    now = time.ticks_ms()
    remain = []
    for ev in events:
        t, k, kind, nid, f, d = ev
        if time.ticks_diff(now, t) >= 0:
            if kind == "on":
                voices[k].freq(f)
                voices[k].duty_u16(d)
                voice_note[k] = nid
            elif voice_note[k] == nid:   # 別の音に上書きされていたら消さない
                voices[k].duty_u16(0)
        else:
            remain.append(ev)
    events[:] = remain

prev_touched = 0
while True:
    touched = read_touch()
    if touched is not None:
        if touched != prev_touched:
            for i in range(12):
                bit = (touched >> i) & 1
                prev_bit = (prev_touched >> i) & 1
                if bit and not prev_bit:
                    print(f"電極{i}: タッチ")
                elif not bit and prev_bit:
                    print(f"電極{i}: リリース")

            time.sleep_ms(1)   # ★追加: 触れ始めの値が安定するのを少し待つ

            # ★変更: 触れている電極のうち、変化量が一番大きいものを選ぶ
            #        (以前は「最後に押したキー」を鳴らしていた)
            deltas = read_deltas()
            if deltas is not None:   # 読み取り失敗時は prev_touched を更新せず、次のループで再試行
                best = None
                best_d = 0
                for i in range(12):
                    if (touched >> i) & 1 and deltas[i] > best_d:
                        best, best_d = i, deltas[i]

                if best != current_key:
                    if best is None:                 # 全部離した → エコー開始
                        schedule_off(current_id)
                    else:                            # 新しい音(または選択が切り替わった)
                        current_id = schedule_on(best)
                    current_key = best
                prev_touched = touched
    run_events()
    time.sleep_ms(2)