# 涓€绾垮崈瀵?路 OneThread

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows x64](https://img.shields.io/badge/Platform-Windows%20x64-blue.svg)](#杩愯鐜--requirements)

**涓€绾垮崈瀵伙紙OneThread锛?* 鏄竴涓湰鍦拌繍琛岀殑銆岀煡璇嗕笘鐣屻€嶇爺绌跺伐鍏凤細鎶婄爺绌朵换鍔＄粍缁囨垚鍙帰绱㈢殑鐭ヨ瘑鍦板浘涓庤皟鏌ヨ矾寰勶紝鏀寔鎺ュ叆浣犺嚜宸辩殑妯″瀷鏈嶅姟锛圤penAI 鍏煎鎺ュ彛锛夛紝鎵€鏈夋暟鎹繚瀛樺湪鏈満锛屼笉涓婁紶浜戠銆?
**OneThread** is a local-first "knowledge world" research tool. It turns research tasks into explorable knowledge maps and investigation paths, lets you connect your own model service (OpenAI-compatible API), and keeps all data on your own machine.

---

## 鍔熻兘 / Features

- **鐮旂┒绌洪棿**锛氭寜涓婚鍒嗙┖闂寸鐞嗙爺绌朵换鍔°€佺煡璇嗗簱涓庛€屼粖鏃ャ€嶅彉鍖栥€?- **鎺㈢储璺緞**锛氭妸涓€娆¤皟鏌ュ睍寮€鎴愬彲鍥炴斁鐨勮矾寰勶紝鏀寔鏃堕棿杞淬€佸€嶉€熶笌鍗曟潯璺嚎鍥炴斁銆?- **鐭ヨ瘑鍦板浘 / 鏄熺洏**锛氬湴鍥句笌鏄熺洏瑙嗗浘锛屾粴杞缉鏀鹃€愬眰鏌ョ湅锛屽彲楂樹寒鍗曚釜鍒嗘敮銆?- **妯″瀷鎺ュ叆**锛氭帴鍏ヤ綘鑷繁鐨勬湇鍔★紙Base URL + API Key锛夛紝鎸夎鑹?鐜妭鍒嗛厤妯″瀷锛涙敮鎸佺绾挎紨绀烘ā寮忥紙鏃犻渶瀵嗛挜锛夈€?- **澶氭潵婧?*锛氬彲鍚敤鐨勬潵婧愪笌鎺堟潈璐﹀彿鍒嗗埆绠＄悊銆?- **鏈湴浼樺厛**锛氳祫鏂欍€佸瘑閽ャ€佺爺绌朵换鍔￠兘瀛樻湰鏈猴紱瀹夎鍖呬笉鎼哄甫寮€鍙戣€呯殑绉佷汉鏁版嵁銆?- **澹伴煶涓庡姩鏁?*锛氫富闊抽噺/闊虫晥闊抽噺銆佸闂撮潤闊炽€佸満鏅幆澧冨０绛夊彲鍒嗗埆閰嶇疆銆?
- **Research spaces** 鈥?manage tasks, knowledge base and "today" changes per topic.
- **Exploration paths** 鈥?replayable investigation routes with timeline, speed control and single-route replay.
- **Knowledge map / star map** 鈥?zoomable layered views with per-branch highlight.
- **Bring your own model** 鈥?connect an OpenAI-compatible service (Base URL + API Key); an offline demo mode works without any key.
- **Multiple sources** 鈥?enable sources and manage authorized accounts separately.
- **Local-first** 鈥?data, keys and tasks stay on your machine; installers ship no personal developer data.
- **Sound & motion** 鈥?separate master/SFX volume, night-time mute and per-scene ambience.

---

## 涓嬭浇 / Download

鏈€鏂板畨瑁呭寘瑙?[Releases](https://github.com/xianfeng0623-ux/OneThread/releases)锛圵indows x64锛岀害 777 MB锛夈€?
Grab the latest installer from [Releases](https://github.com/xianfeng0623-ux/OneThread/releases) (Windows x64, ~777 MB).

> 瀹夎绋嬪簭鏈仛鏁板瓧绛惧悕锛屽彲鐢ㄥ悓鐩綍鐨?`SHA256.txt` 鏍￠獙涓嬭浇瀹屾暣鎬с€?> The installer is not code-signed; verify the download with the `SHA256.txt` in the same release.

---

## 杩愯鐜 / Requirements

| 缁勪欢 | 鐗堟湰 / 璇存槑 |
|---|---|
| 绯荤粺 | Windows 10 / 11 x64锛堝甫 Microsoft Edge锛?|
| 纾佺洏 | 鑷冲皯 2 GB 鍙敤绌洪棿 |
| Python | 3.12锛堝畨瑁呭寘鍐呯疆 `components/python`锛?|
| Node.js | 24.x锛堝畨瑁呭寘鍐呯疆 `components/node`锛?|
| 妯″瀷 | 鍙€夛紝OpenAI 鍏煎鎺ュ彛 |

> 浠撳簱**涓嶅寘鍚?* `components/` 涓?`runtime/`锛堣繍琛岀幆澧冧笌鏈湴鏁版嵁锛夛紝璇蜂粠 Release 瀹夎锛屾垨鎸変笅鏂囪嚜琛屽噯澶囦緷璧栥€?> The repository **excludes** `components/` and `runtime/` (runtime environments and local data). Use the Release installer, or prepare dependencies yourself as described below.

### 浠庢簮鐮佽繍琛?/ Run from source

1. 鍑嗗 Python 3.12 涓?Node.js 24锛屽苟瀹夎渚濊禆锛?   ```powershell
   python -m pip install -r requirements-mem0.txt
   ```
   `vendor/` 鍐呭凡闄勫甫 `dsh-search`銆乣harness`銆乣pocketflow`銆乣readers` 绛夌涓夋柟杩愯搴擄紝鏃犻渶棰濆瀹夎銆?
2. 寮€鍙戞ā寮忕洿鎺ュ惎鍔ㄦ闈㈢锛堥粯璁ょ洃鍚?`127.0.0.1:18741`锛夛細
   ```powershell
   python desktop.py
   ```

3. 杩愯娴嬭瘯锛?   ```powershell
   python -B -m unittest discover -p "test_*.py"
   ```

1. Prepare Python 3.12 and Node.js 24, then install dependencies:
   ```powershell
   python -m pip install -r requirements-mem0.txt
   ```
   Third-party runtime libraries (`dsh-search`, `harness`, `pocketflow`, `readers`) are bundled under `vendor/`.

2. Start the desktop app in development mode (listens on `127.0.0.1:18741`):
   ```powershell
   python desktop.py
   ```

3. Run tests:
   ```powershell
   python -B -m unittest discover -p "test_*.py"
   ```

---

## 鐩綍缁撴瀯 / Project layout

```
.
鈹溾攢鈹€ desktop.py            # 妗岄潰绔叆鍙?/ desktop entry
鈹溾攢鈹€ qianxun.py            # 鍙戝竷鐗堝叆鍙?/ release entry
鈹溾攢鈹€ build.py              # 鍓嶇椤甸潰鏋勫缓 / UI bundling
鈹溾攢鈹€ install_layout.py     # 瀹夎璺緞甯冨眬 / install layout
鈹溾攢鈹€ *.py                  # 鍚庣妯″潡 / backend modules
鈹溾攢鈹€ *.js *.css *.html     # 鍓嶇鐣岄潰 / frontend
鈹溾攢鈹€ models/               # 鏈湴鍚戦噺妯″瀷锛坆ge-small-zh锛?/ local embedding model
鈹溾攢鈹€ vendor/               # 绗笁鏂硅繍琛屽簱 / bundled third-party libraries
鈹溾攢鈹€ tools/                # 鎵撳寘涓庢牎楠岃剼鏈?/ build & release tooling
鈹溾攢鈹€ test_*.py             # 鍗曞厓娴嬭瘯 / unit tests
鈹溾攢鈹€ README.md
鈹溾攢鈹€ LICENSE
鈹斺攢鈹€ .gitignore
```

`components/`锛坣ode/python/edge 绛夎繍琛岀幆澧冿級涓?`runtime/`锛堢紦瀛樸€佹暟鎹簱銆丏PAPI 鍑嵁锛?*涓嶅叆搴?*锛岀敱瀹夎鍖呮垨鏈満鐜鎻愪緵銆?
`components/` (bundled node/python/edge runtimes) and `runtime/` (caches, databases, DPAPI credentials) are **not tracked**; they come from the installer or your local setup.

---

## 浣跨敤璇存槑 / Usage

1. 瀹夎鍚庝粠寮€濮嬭彍鍗曞惎鍔ㄣ€屼竴绾垮崈瀵汇€嶃€?2. **鏂版墜妯″紡**浼氬紩瀵兼帴鍏ユā鍨嬨€侀€夋嫨鏉ユ簮銆佹彁鍑鸿嚜宸辩殑闂锛屽啀瑙傚療瀹為檯鎺㈢储璺緞銆傜湡瀹炴ā鍨嬭皟鐢ㄥ彲鑳芥敹璐广€?3. **楂樼骇妯″紡**鐩存帴杩涘叆涓荤晫闈紱鍙湪銆岃缃?鈫?浣跨敤寮曞銆嶅垏鎹㈠埌銆岀绾挎紨绀恒€嶏紙鏃犻渶妯″瀷瀵嗛挜锛夈€?4. 涓荤晫闈㈠悜涓婃粴鍔ㄨ繘鍏ャ€屼粖鏃ャ€嶏紝鍚戜笅婊氬姩杩涘叆銆岀煡璇嗗湴鍥俱€嶃€?5. 妯″瀷鎺ュ叆锛氥€岃缃?鈫?妯″瀷涓?Agent銆嶁啋 濉啓鏈嶅姟鍚嶃€丅ase URL銆丄PI Key 鈫?鑾峰彇妯″瀷 鈫?淇濆瓨鎺ュ叆銆?
瀹屾暣璇存槑瑙?[浣跨敤璇存槑.md](浣跨敤璇存槑.md)銆?
1. After installing, launch "涓€绾垮崈瀵? from the Start menu.
2. **Beginner mode** walks you through connecting a model, choosing sources, and observing the exploration path. Real model calls may incur charges.
3. **Advanced mode** goes straight to the main screen; switch to **Offline demo** (no key needed) in Settings 鈫?Guide.
4. Scroll up on the main screen for "Today", down for the "Knowledge Map".
5. Model setup: Settings 鈫?Models & Agents 鈫?fill in service name, Base URL and API Key 鈫?fetch models 鈫?save.

---

## 寮€婧愬崗璁?/ License

鏈」鐩熀浜?[MIT License](LICENSE) 寮€婧愶紝鐗堟潈褰掋€屼竴绾垮崈瀵汇€嶆墍鏈夈€?This project is licensed under the [MIT License](LICENSE), Copyright (c) 2026 涓€绾垮崈瀵?(OneThread).

`vendor/` 涓嬬殑绗笁鏂瑰簱鍚勮嚜閬靛惊鍏跺師鏈夎鍙瘉锛岃瑙佸搴旂洰褰曞唴鐨?LICENSE 鏂囦欢銆?Third-party libraries under `vendor/` retain their own licenses; see the LICENSE files in each subdirectory.
