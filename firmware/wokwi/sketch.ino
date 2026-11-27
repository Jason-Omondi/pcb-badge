// Wokwi simulation of the badge (same behaviour as ../main.c, Arduino style).
// Open https://wokwi.com, create a new "ATtiny85" project, then paste this file
// and diagram.json. Press Play; restart the simulation = pressing REPLAY.

const uint8_t LED_ORDER[5] = {3, 4, 0, 1, 2};   // D1..D5 left to right -> PB3 PB4 PB0 PB1 PB2
const unsigned UNIT_MS = 120;
const char *MESSAGE = "JASON-OMONDI";

const char *morseFor(char c) {
  static const char *table[] = {
    ".-", "-...", "-.-.", "-..", ".", "..-.", "--.", "....", "..", ".---", "-.-", ".-..", "--",
    "-.", "---", ".--.", "--.-", ".-.", "...", "-", "..-", "...-", ".--", "-..-", "-.--", "--.."};
  static const char *digits[] = {"-----", ".----", "..---", "...--", "....-", ".....", "-....", "--...", "---..", "----."};
  if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
  if (c >= 'A' && c <= 'Z') return table[c - 'A'];
  if (c >= '0' && c <= '9') return digits[c - '0'];
  if (c == '-') return "-....-";
  return nullptr;
}

void all(bool on) { for (uint8_t i = 0; i < 5; i++) digitalWrite(LED_ORDER[i], on); }

void sweep() {
  for (uint8_t i = 0; i < 5; i++) { all(false); digitalWrite(LED_ORDER[i], HIGH); delay(70); }
  all(false); delay(400);
}

void sendChar(char c) {
  const char *code = morseFor(c);
  if (!code) return;
  for (; *code; code++) {
    all(true); delay((*code == '.' ? 1 : 3) * UNIT_MS);
    all(false); delay(UNIT_MS);
  }
  delay(2 * UNIT_MS);
}

void setup() {
  for (uint8_t i = 0; i < 5; i++) pinMode(LED_ORDER[i], OUTPUT);
  sweep();
  for (uint8_t r = 0; r < 2; r++) {
    for (const char *m = MESSAGE; *m; m++) sendChar(*m);
    delay(4 * UNIT_MS);
  }
  sweep();
}

void loop() {}  // the real firmware sleeps here until REPLAY is pressed
