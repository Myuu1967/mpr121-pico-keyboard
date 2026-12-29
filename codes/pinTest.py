from machine import Pin, PWM
import time

# ver2_Output（改造後）のスピーカーの配線テスト
# 1ピンずつ、別の音（ド・レ・ミ・ファ）を2秒おきに順番に鳴らす。
# 鳴らない音があれば、そのピンの配線を確かめる。
#
# 4本の抵抗は合流点でつながっている。休んでいるピンが LOW を出すと信号が
# そちらへ逃げて小さくなるので、鳴らすピンだけを PWM にし、終わったら入力
# （ハイインピーダンス）に戻す。

TESTS = [
    (15, 262, "ド"),    # R18（元の配線）
    (13, 294, "レ"),    # R20（元の配線）
    (11, 330, "ミ"),    # R19（改造: GP14 の代わり）
    (18, 349, "ファ"),  # R21（改造: GP12 の代わり）
]

DUTY = 32768        # duty 50%=32768 で矩形波の音量が最大
ON_MS = 1500        # 鳴らす長さ
INTERVAL_MS = 2000  # 次の音までの間隔

# 最初は4本とも入力にしておく
for pin, freq, name in TESTS:
    Pin(pin, Pin.IN)

pwm = None
print("配線テスト開始（Ctrl+C で止める）")
try:
    while True:
        for pin, freq, name in TESTS:
            print(f"GP{pin}: {name} ({freq}Hz)")
            pwm = PWM(Pin(pin))
            pwm.freq(freq)
            pwm.duty_u16(DUTY)
            time.sleep_ms(ON_MS)
            pwm.duty_u16(0)
            pwm.deinit()
            pwm = None
            Pin(pin, Pin.IN)        # 入力に戻して合流点から切り離す
            time.sleep_ms(INTERVAL_MS - ON_MS)

except KeyboardInterrupt:
    pass
finally:
    if pwm:
        pwm.duty_u16(0)
        pwm.deinit()
    for pin, freq, name in TESTS:
        Pin(pin, Pin.IN)
    print("停止")
