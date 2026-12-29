# mpr121-pico-keyboard

MPR121 の12鍵タッチ鍵盤（まりもさん（X:@marimo_linux）の鍵盤）と Raspberry Pi Pico（MicroPython）で作った楽器のコードです。
①では単音 → 和音 → エコー → ビブラートと、順番に作っていきました。②では、セミ・カエル・虫・汽車の効果音を作りました。

解説記事（はてなブログ）

- ①：[タッチ鍵盤と Pico で楽器を作る ― 和音とビブラート、エコー](https://tanuki-bayashin.hatenablog.com/entry/2026/12/02/195416)
- ②：[タッチ鍵盤と Pico で楽器を作る - 効果音編](https://tanuki-bayashin.hatenablog.com/entry/2026/12/28/225458)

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

## スピーカーのピン

コードの中の `VOICE_PINS` が、スピーカーにつないだピンです。

| コード | VOICE_PINS |
|---|---|
| ①（`chord_pwm.py`・`chord_key.py`） | GP15・GP13 |
| ①（`echo_key.py`・`echoAndVibrato.py`） | GP15・GP14・GP13・GP12 |
| ②（効果音の4本・`pinTest.py`） | GP15・GP13・GP11・GP18 |

RP2040 の PWM は、隣り合う2本のピンが1つのスライスを分け合います。同じスライスの2本は周波数が共通になります。
①のときの出力装置は GP12/13（スライス6）と GP14/15（スライス7）で、別々の音程を鳴らせるのは2音まででした。
②では出力装置の基板のパターンをカットして、ピンを GP15・GP13・GP11・GP18（スライス 7・6・5・1）に変えました（②の記事を参照）。

改造前（①）

<img src="images/board_before.jpg" alt="改造前の出力装置" width="400">

改造後（②）。GP11 を R19 に、GP18 を R21 に配線しています

<img src="images/board_mod1.jpg" alt="改造後の出力装置（R19 への配線）" width="400"> <img src="images/board_mod2.jpg" alt="改造後の出力装置（R19・R21 への配線）" width="400">

## ファイル

### ①楽器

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

### ②効果音

0〜2番のボイスでトーンを、3番のボイスでノイズを出します。キーを押しているあいだ鳴き声を繰り返し、離すと余韻を残して止まります。

| ファイル | 内容 |
|---|---|
| `codes/pinTest.py` | 配線の確認。GP15・GP13・GP11・GP18 で、ド・レ・ミ・ファを1本ずつ鳴らす |
| `codes/cicada_key.py` | セミ。電極0＝ヒグラシ、1＝ミンミンゼミ、2＝アブラゼミ、3＝ツクツクボウシ |
| `codes/flog.py` | カエル。電極0＝アマガエル、1＝ウシガエル、2＝カジカガエル |
| `codes/insects.py` | 虫。電極0＝スズムシ、1＝エンマコオロギ、2＝マツムシ、3＝クツワムシ |
| `codes/kiteki.py` | 汽車。電極0〜9＝汽笛（キーごとに音程が変わる3和音）、10＝シュー（蒸気）、11＝シュッシュッ（排気） |

## ライセンス

MIT License（[LICENSE](LICENSE)）
