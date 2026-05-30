# 🌍 Agent Dünyası — İlk İnsandan Çoğalan Simülasyon

Agent-tabanlı bir dünya simülasyonu: küçük bir **kurucu insan kohortundan** başlayıp,
agent'ların **algı → karar → eylem** döngüsüyle yiyecek toplayıp eşleşerek ve üreyerek
**adım adım çoğaldığı** bir model. Karar verme bir `Brain` arayüzünün arkasındadır:

- **`HeuristicBrain`** — varsayılan, hızlı, offline kural-tabanlı motor (gerçek-zaman oyun için).
- **`LLMBrain`** — her agent kararını Claude (Anthropic) ile, **tool-use + prompt caching**
  kullanarak verir (`ANTHROPIC_API_KEY` gerektirir; batch/analiz için).

İki çalışma biçimi vardır:

| Mod | Komut | Çıktı |
|-----|-------|-------|
| 🎮 **İnteraktif "God Mode" oyun** | `python -m sim.serve` → http://localhost:8000 | Tarayıcıda canlı, müdahaleli simülasyon |
| 🎞 **Batch + görselleştirme** | `python -m sim.run --steps 200 --founders 6` | `outputs/population.png`, `world.gif`, `metrics.csv` |

## Kurulum

```bash
pip install -r requirements.txt          # LLM için ayrıca: pip install anthropic
```

## 🎮 God Mode (tarayıcı oyunu)

```bash
python -m sim.serve         # sonra tarayıcıda http://localhost:8000
```

Tanrı güçlerin:

- **Zaman:** Oynat / Duraklat, hız (1–20 adım/sn), tek adım, Reset.
- **🌾 Yiyecek:** haritaya tıkla → bereket bırak.
- **🔥 Kıtlık:** bir bölgeyi kurut.
- **👶 Doğur (spawn):** istediğin yere yeni bir yetişkin ekle.
- **⚡ Öldür (smite):** bir agent'a tıkla → anında öldür.
- **🔍 İncele:** bir agent'a tıkla → yaş/enerji/cinsiyet, genom, ebeveyn/çocuklar,
  anılar ve **son verdiği karar + gerekçesi** yan panelde canlı görünür.

## 🎞 Batch çalıştırma

```bash
python -m sim.run --steps 200 --founders 6 --seed 7
python -m sim.run --mode asexual --founders 1     # tek "ilk insan"dan tomurcuklanma
python -m sim.run --brain llm --steps 20          # Claude ile (ANTHROPIC_API_KEY gerekli)
```

## Model kuralları (özet)

- **Dünya:** torus grid; her hücrede yenilenen **yiyecek** (taşıma kapasitesi sağlar).
- **Agent:** yaş, cinsiyet, enerji, kısa bellek, basit **genom** (kalıtım + mutasyon).
- **Yaşam döngüsü:** her adım yaşlanma + metabolizma; yiyecek topla/ye → enerji.
- **Üreme:** iki uygun yetişkin komşuyken (enerji + yaş + cooldown) → yeni çocuk
  (özellikler ebeveynlerden + mutasyon). `asexual` modda tek birey tomurcuklanır.
- **Ölüm:** açlık (enerji ≤ 0) veya yaşlılık.

Tüm parametreler `sim/config.py` (`SimConfig`) içinde.

## Mimari

```
sim/
  config.py      SimConfig — tüm parametreler
  perception.py  Perception — agent'ın gördüğü dünya kesiti
  memory.py      agent başına kısa olay belleği
  brains/        base.py (Brain + Action) · heuristic.py · llm.py (Claude)
  agents.py      HumanAgent — algı, eylem, üreme, ölüm
  model.py       World (Mesa 3.x) — grid, kaynak, doğum/ölüm kuyrukları, tanrı komutları
  viz.py         population.png + world.gif
  run.py         batch CLI
  serve.py       FastAPI + WebSocket god-mode sunucusu
web/             index.html · style.css · app.js (canvas önyüz)
tests/           test_model.py
```

## Testler

```bash
pytest -q
```

## Notlar

- Gerçek-zaman oyun `HeuristicBrain` kullanır (her tick çok sayıda agent → LLM gerçek-zaman
  için yavaş/pahalı). LLM brain batch modunda anlamlıdır; ölçek için
  Message Batches API ile karar toplulaştırma ve dağıtık koşum (Kubernetes) tasarım
  dokümanında "gelecek çalışma" olarak ele alınır.
