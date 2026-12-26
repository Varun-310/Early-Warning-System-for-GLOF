// Brim gateway: ESP32 + SX1278. Hears the three stations over LoRa and passes
// each packet, unchanged, to the Brim server. Settings live in secrets.h.
#include <WiFi.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <LoRa.h>
#include "secrets.h"   // copy secrets.example.h to secrets.h; it is ignored by git

const int PIN_SS = 5, PIN_RST = 14, PIN_DIO0 = 2;
const int QUEUE = 24;
String waiting[QUEUE];
int head = 0, held = 0;
unsigned long lastTry = 0;

void connectWifi() {
  if (WiFi.status() == WL_CONNECTED || millis() - lastTry < 10000) return;
  lastTry = millis();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

bool deliver(const String &packet) {
  HTTPClient http;
  http.setTimeout(4000);
  if (!http.begin(String(BRIM_URL) + "/api/ingest/" + LAKE_ID)) return false;
  http.addHeader("Content-Type", "text/plain");
  http.addHeader("X-Brim-Key", BRIM_KEY);
  int code = http.POST(packet);
  http.end();
  // 422 means the packet itself is damaged; sending it again will not help.
  if (code != 200) Serial.printf("Server answered %d\n", code);   // 401 or 403: check the key. 404: check LAKE_ID
  return code == 200 || code == 413 || code == 422;
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  LoRa.setPins(PIN_SS, PIN_RST, PIN_DIO0);
  while (!LoRa.begin(433E6)) { Serial.println("LoRa radio not found"); delay(1000); }
  LoRa.setSyncWord(0xA5);
  LoRa.enableCrc();
}

void loop() {
  int size = LoRa.parsePacket();
  if (size > 0) {
    String packet;
    packet.reserve(size);
    while (LoRa.available()) packet += (char)LoRa.read();
    // Keep the newest packets when the network is down.
    waiting[(head + held) % QUEUE] = packet;
    if (held < QUEUE) held++; else head = (head + 1) % QUEUE;
    Serial.printf("RSSI %d  %s\n", LoRa.packetRssi(), packet.c_str());
  }
  connectWifi();
  if (held > 0 && WiFi.status() == WL_CONNECTED && deliver(waiting[head])) {
    waiting[head] = "";
    head = (head + 1) % QUEUE;
    held--;
  }
}
