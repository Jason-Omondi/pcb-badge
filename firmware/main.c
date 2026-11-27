/*
 * PCB business card - Morse beacon firmware for ATtiny85
 *
 * On power-up or when REPLAY (reset) is pressed:
 *   1. a left-to-right sweep across the 5 LEDs
 *   2. the GitHub handle "Jason-Omondi" in Morse code, twice (all LEDs flash together)
 *   3. a closing sweep
 *   4. power-down sleep (< 1 uA) until REPLAY is pressed again - no power switch needed
 *
 * Timing follows ITU-R M.1677: dot = 1 unit, dash = 3, gap inside a letter = 1,
 * gap between letters = 3. UNIT_MS = 120 ms is about 10 words per minute.
 *
 * Clock: factory default fuses (internal 8 MHz RC / 8 = 1 MHz).
 * Build:  make            Flash (SOIC-8 clip + USBasp):  make flash
 */
#define F_CPU 1000000UL

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <avr/sleep.h>
#include <avr/wdt.h>
#include <util/delay.h>

#define UNIT_MS   120
#define REPEATS   2

/* LEDs D1..D5 from left to right on the card -> port bits (matches tools/design.py LED_PORT) */
static const uint8_t LED_ORDER[5] = { PB3, PB4, PB0, PB1, PB2 };
#define LED_MASK (_BV(PB0) | _BV(PB1) | _BV(PB2) | _BV(PB3) | _BV(PB4))

static const char MESSAGE[] PROGMEM = "JASON-OMONDI";

/* "<char><code>|" records; tools/test_morse.py checks every entry against the ITU table */
static const char MORSE[] PROGMEM =
    "A.-|B-...|C-.-.|D-..|E.|F..-.|G--.|H....|I..|J.---|K-.-|L.-..|M--|"
    "N-.|O---|P.--.|Q--.-|R.-.|S...|T-|U..-|V...-|W.--|X-..-|Y-.--|Z--..|"
    "0-----|1.----|2..---|3...--|4....-|5.....|6-....|7--...|8---..|9----.|"
    "--....-|";

static void wait_units(uint8_t n)
{
    while (n--) _delay_ms(UNIT_MS);
}

static void leds(uint8_t on)
{
    if (on) PORTB |= LED_MASK; else PORTB &= (uint8_t)~LED_MASK;
}

/* Returns a pointer (in flash) to the code for c, or 0 if c has no Morse code. */
static const char *morse_for(char c)
{
    if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
    const char *p = MORSE;
    for (;;) {
        char k = pgm_read_byte(p);
        if (k == 0) return 0;
        if (k == c) return p + 1;
        while (pgm_read_byte(p) != '|') p++;   /* skip to the next record */
        p++;
    }
}

static void send_char(char c)
{
    const char *p = morse_for(c);
    if (!p) return;
    for (char s; (s = pgm_read_byte(p)) == '.' || s == '-'; p++) {
        leds(1);
        wait_units(s == '.' ? 1 : 3);
        leds(0);
        wait_units(1);                 /* gap inside a letter */
    }
    wait_units(2);                     /* + 1 already waited = 3-unit letter gap */
}

static void sweep(void)
{
    for (uint8_t i = 0; i < 5; i++) {
        PORTB = (PORTB & (uint8_t)~LED_MASK) | _BV(LED_ORDER[i]);
        _delay_ms(70);
    }
    leds(0);
    _delay_ms(400);
}

static void power_down(void)
{
    leds(0);
    ADCSRA &= (uint8_t)~_BV(ADEN);     /* ADC off */
    ACSR |= _BV(ACD);                  /* analog comparator off */
    PRR = _BV(PRTIM1) | _BV(PRTIM0) | _BV(PRUSI) | _BV(PRADC);
    set_sleep_mode(SLEEP_MODE_PWR_DOWN);
    cli();                             /* nothing wakes us except RESET (the REPLAY button) */
    sleep_enable();
#ifdef sleep_bod_disable
    sleep_bod_disable();
#endif
    sleep_cpu();
    for (;;) ;
}

int main(void)
{
    MCUSR = 0;
    wdt_disable();
    DDRB = LED_MASK;                   /* LED pins as outputs, everything else input */
    PORTB = 0;

    sweep();
    for (uint8_t r = 0; r < REPEATS; r++) {
        char c;
        for (const char *m = MESSAGE; (c = pgm_read_byte(m)); m++)
            send_char(c);
        wait_units(4);                 /* + 3 from the last letter = 7-unit word gap */
    }
    sweep();
    power_down();
}
