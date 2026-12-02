# mpr121-pico-keyboard

MPR121 の12鍵タッチ鍵盤（まりもさん（X:@marimo_linux）の鍵盤）と Raspberry Pi Pico（MicroPython）で作った楽器のコードです。
単音 → 和音 → エコー → ビブラートと、順番に作っていきました。

解説記事（はてなブログ）：https://tanuki-bayashin.hatenablog.com/entry/2026/12/02/195416

![装置の全体](images/device.jpg)

## 使ったもの

| 部品 | 内容 |
|---|---|
| 鍵盤 | まりもさんの鍵盤（MPR121、12鍵、I2C アドレス 0x5A） |
| マイコン | Raspberry Pi Pico（MicroPython） |
| 出力 | 自作 CPU「TB-04」の出力装置（Output Board for TB-04 ver2、スピーカー付き） |

## 配線

| 鍵盤側 | Pico 側 |
|---|---|
| 3V3 | 3V3 |
| SDA | GP20 |
| SCL | GP21 |
| GND | GND |

スピーカーは GP15・GP14・GP13・GP12 につながっています。
RP2040 の PWM は GP12/13 がスライス6、GP14/15 がスライス7 で、同じスライスの2本は周波数が共通になるため、別々の音程を鳴らせるのは2音までです。

## ファイル

| ファイル | 内容 |
|---|---|
| `codes/readAddress.py` | I2C スキャン（0x5A が見つかるか確認） |
| `codes/printTouched.py` | MPR121 を初期化し、タッチとリリースを表示 |
| `codes/mesureKeyThresh.py` | 閾値を決めるための測定 |
| `codes/mesureKeyThresh2.py` | 閾値を決めるための測定（電極0〜3の測定値・基準値・差を表示） |
| `codes/playNotes.py` | 単音。12鍵＝C4〜B4 の半音。触れている電極のうち「基準値−測定値」が最大のものを鳴らす |
| `codes/chord_touch.py` | 和音。1本の PWM で、押された音を 10ms ごとに切り替える |
| `codes/chord_pwm.py` | 和音。2本の PWM（GP15・GP13）で2音を同時に鳴らす |
| `codes/chord_key.py` | 1鍵でコードを鳴らす（構成音の先頭2つ＝ルートと3度） |
| `codes/echo_key.py` | エコー。4本の PWM を遅延タップにして、150ms おきに音量を 0.6 倍ずつ下げる |
| `codes/vibrato.py` | ビブラート（単音） |
| `codes/echoAndVibrato.py` | エコーとビブラートを組み合わせたもの |

## ライセンス

MIT License（[LICENSE](LICENSE)）
