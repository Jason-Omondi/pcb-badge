# ATtiny85 Morse badge firmware
# Needs avr-gcc + avr-libc + avrdude (e.g. from the Arduino IDE or the avr-gcc Windows toolchain).
# Programming: SOIC-8 test clip on U1 + any ISP programmer (USBasp shown). Remove the coin cell first,
# the programmer powers the board.

MCU      = attiny85
F_CPU    = 1000000UL
PROGRAMMER ?= usbasp
CFLAGS   = -mmcu=$(MCU) -DF_CPU=$(F_CPU) -Os -Wall -Wextra -std=c11 -flto

all: badge.hex

badge.elf: main.c
	avr-gcc $(CFLAGS) -o $@ $<
	avr-size --mcu=$(MCU) -C $@

badge.hex: badge.elf
	avr-objcopy -O ihex -R .eeprom $< $@

flash: badge.hex
	avrdude -c $(PROGRAMMER) -p $(MCU) -U flash:w:badge.hex:i

# factory default fuses: 1 MHz internal clock, BOD off (keeps sleep current < 1 uA)
fuses:
	avrdude -c $(PROGRAMMER) -p $(MCU) -U lfuse:w:0x62:m -U hfuse:w:0xDF:m -U efuse:w:0xFF:m

clean:
	rm -f badge.elf badge.hex

.PHONY: all flash fuses clean
