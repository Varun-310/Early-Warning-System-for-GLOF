# Field stations

Three ESP32 stations report over LoRa (433 MHz, sync word `0xA5`, CRC on) to one gateway. `receiver/receiver.ino` forwards every packet to `POST /api/ingest/<lake>`. Once a channel has sent a real reading it never shows simulated values again until the server restarts; if it falls silent for 30 minutes it shows as missing.

Field data is off by default. Set a long random `BRIM_KEY` on the server and the same value in `secrets.h`, and start the server so the gateway can reach it: `python run.py --host 0.0.0.0`. The key travels over plain HTTP, so keep both on a private network. The gateway proves itself to the server with this key, but the radio packets are not signed yet, so they could be forged or replayed. Before field use, each station needs its own key and a rising counter in every packet, and the server needs HTTPS.

Field input is a connection test for now. The demo clock runs faster than real time, so forecasts made from real readings are not valid yet.

| Station | Sensors | Packet |
| --- | --- | --- |
| 1, on the dam | MPU6050, DHT22, vibration | `Sender_1: Accel X: 0.12 m/s^2,Accel Y: 0.03 m/s^2,Accel Z: 9.79 m/s^2,Temperature: 3.1 °C,Humidity: 71 %,Vibration: 42 ADC` |
| 2, at the outlet | GPS, flow, DS18B20, turbidity | `Sender_2: Lat:27.91,Lon:88.19,Alt:5190,WaterTemp:2.4,FlowRate:3.8,Turbidity:14,Battery%:88 %` |
| 3, in the lake | pressure transducer, rain gauge, piezometer | `Sender_3: Level:0.42,Rain:0.2,Pore:36.1,Battery%:91 %` |

Units: flow m³/s, turbidity NTU, level metres above the outlet, rain mm per 10 minutes, pore pressure kPa. Stations 1 and 2 keep the format of the original build. Station 3 and the turbidity probe are new. Tilt is measured against the first packet after the server starts, so start the server while the dam is at rest.

Try it without hardware:

```
curl -X POST -H "X-Brim-Key: YOUR_KEY" http://localhost:8000/api/ingest/south-lhonak --data "Sender_3: Level:3.9,Rain:2.4,Pore:61"
```

The sender sketches for the stations were not in the original repository and still need to be written against this table. The firmware here has not been run on a board.
