"""Public warnings as Common Alerting Protocol 1.2 (the format India's SACHET platform uses)."""
import math
import uuid
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

LEVEL = {"watch": ("Possible", "Moderate", "Future"), "warning": ("Likely", "Severe", "Expected"), "outburst": ("Observed", "Extreme", "Immediate")}
TEXT = {
    "en": dict(exercise="EXERCISE. ", watch="Outburst watch for {lake} lake. Stay away from the river and be ready to move.",
               warning="Outburst warning for {lake} lake. Move people and animals away from the river now.",
               outburst="Flood released from {lake} lake. Go to high ground now. Do not cross bridges.",
               if_burst="{place}: if the lake bursts, water could arrive about {min} minutes later.",
               reach="{place}: water may arrive in about {min} minutes.", there="{place}: water may already be there."),
    "hi": dict(exercise="अभ्यास। ", watch="{lake} झील के फटने की आशंका है। नदी से दूर रहें और निकलने के लिए तैयार रहें।",
               warning="{lake} झील फटने की चेतावनी। लोगों और पशुओं को अभी नदी से दूर ले जाएँ।",
               outburst="{lake} झील से बाढ़ निकल चुकी है। तुरंत ऊँची जगह जाएँ। पुल पार न करें।",
               if_burst="{place}: झील फटी तो पानी लगभग {min} मिनट बाद पहुँच सकता है।",
               reach="{place}: पानी लगभग {min} मिनट में पहुँच सकता है।", there="{place}: पानी पहुँच चुका हो सकता है।"),
    "ne": dict(exercise="अभ्यास। ", watch="{lake} ताल फुट्न सक्ने सम्भावना छ। नदीबाट टाढा बस्नुहोस् र निस्कन तयार रहनुहोस्।",
               warning="{lake} ताल फुट्ने चेतावनी। मानिस र पशुलाई अहिले नै नदीबाट टाढा लैजानुहोस्।",
               outburst="{lake} तालबाट बाढी निस्किसकेको छ। तुरुन्त अग्लो ठाउँमा जानुहोस्। पुल नतर्नुहोस्।",
               if_burst="{place}: ताल फुटेमा पानी करिब {min} मिनेटपछि आइपुग्न सक्छ।",
               reach="{place}: पानी करिब {min} मिनेटमा आइपुग्न सक्छ।", there="{place}: पानी आइपुगिसकेको हुन सक्छ।"),
}


def messages(lake, stage, places, elapsed=0):
    """elapsed: minutes since the outburst, so arrival times count down."""
    out = {}
    for lang, t in TEXT.items():
        lines = [t["exercise"] + t[stage].format(lake=lake["name"])]
        if stage == "warning":
            lines += [t["if_burst"].format(place=p["name"], min=p["minutes"]) for p in places[:4]]
        elif stage == "outburst":
            ahead = [p for p in places if p["minutes"] > elapsed]
            lines += [t["there"].format(place=p["name"]) for p in places if p["minutes"] <= elapsed][-2:]
            lines += [t["reach"].format(place=p["name"], min=round(p["minutes"] - elapsed)) for p in ahead[:4]]
        out[lang] = " ".join(lines)
    return out


def circles(lake, radius=2.0):
    """CAP circles (lat,lon km) that cover the lake and the whole river without gaps."""
    out = [(lake["lat"], lake["lon"])]
    last = None
    for lon, lat, *_ in lake["path"]:
        if last is None or math.hypot((lat - last[0]) * 111, (lon - last[1]) * 111 * math.cos(math.radians(lat))) >= radius * .7:
            out.append((lat, lon))
            last = (lat, lon)
    return [(round(a, 4), round(b, 4), radius) for a, b in out]


def cap(lake, stage, places, elapsed=0):
    certainty, severity, urgency = LEVEL[stage]
    now = datetime.now(timezone.utc).replace(microsecond=0)
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S-00:00")         # CAP 1.2 writes UTC this way
    area = "\n".join(f"      <circle>{a},{b} {r}</circle>" for a, b, r in circles(lake))
    infos = "".join(f"""
  <info>
    <language>{lang}</language>
    <category>Geo</category>
    <event>Glacial lake outburst flood</event>
    <responseType>{'Prepare' if stage == 'watch' else 'Evacuate'}</responseType>
    <urgency>{urgency}</urgency>
    <severity>{severity}</severity>
    <certainty>{certainty}</certainty>
    <expires>{stamp(now + timedelta(hours=6))}</expires>
    <senderName>Brim</senderName>
    <description>{escape(text)}</description>
    <area>
      <areaDesc>{escape(lake['name'])} lake and the river below it</areaDesc>
{area}
    </area>
  </info>""" for lang, text in messages(lake, stage, places, elapsed).items())
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
  <identifier>brim-{uuid.uuid4()}</identifier>
  <sender>brim@localhost</sender>
  <sent>{stamp(now)}</sent>
  <status>Exercise</status>
  <msgType>Alert</msgType>
  <scope>Public</scope>{infos}
</alert>
"""
