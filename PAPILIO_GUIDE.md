# Papilio Retrocade Board Programming Guide

This guide explains how to use pesptool to program FPGA bitstreams to the Papilio Retrocade 20K board.

## Overview

The Papilio Retrocade Board uses an ESP32-S3 SuperMini module to program the Tang Primer 20K FPGA via SPI. This modified version of esptool (renamed to pesptool) simplifies FPGA bitstream programming with Papilio-specific defaults.

### Important Prerequisite: Bootloader

**The Tang Primer 20K FPGA must first be programmed with the Papilio Tang Bootloader** for pesptool to work. This bootloader is a small FPGA design that acts as a bridge, connecting the ESP32-S3's SPI interface to the Tang Primer's flash chip through the FPGA fabric.

**Bootloader Repository**: [https://github.com/Papilio-Labs/papilio_tang_bootloader](https://github.com/Papilio-Labs/papilio_tang_bootloader)

The bootloader provides:
- **Multi-Boot Architecture**: Uses Gowin's built-in multi-boot feature to load from address 0x00 on power-up
- **SPI Passthrough**: Routes ESP32 SPI signals (CLK, MISO, MOSI, CS) to the FPGA's flash chip
- **Configurable Timeout**: Keeps the passthrough active while programming is in progress (default 5 seconds)
- **Auto-Boot to User Design**: After timeout, automatically reconfigures FPGA from address 0x100000 where your design is stored

This bootloader must be programmed **once** using JTAG (via Gowin Programmer or similar tool) to address 0x00 before pesptool can be used.

## Hardware Architecture

```
┌─────────────────────┐         SPI Connection        ┌──────────────────────┐
│   ESP32-S3 SuperMini│◄─────────────────────────────►│ Tang Primer 20K FPGA │
│                     │                                │ (Gowin GW2A)         │
│  - USB-C Interface  │  CLK:  GPIO12 → FPGA         │                      │
│  - Serial Bootloader│  MISO: GPIO9  ← FPGA         │  - 20,736 LUTs       │
│  - WiFi/BLE         │  MOSI: GPIO11 → FPGA         │  - 128MB DDR3        │
│                     │  HD:   GPIO26 → FPGA         │  - 32Mbit Flash      │
│                     │  CS:   GPIO10 → FPGA         │                      │
└─────────────────────┘                                └──────────────────────┘
                              ↑ Routed through FPGA ↑
                         ┌────────────────────────────────┐
                         │   Papilio Tang Bootloader      │
                         │   (FPGA Design at 0x00)        │
                         │                                │
                         │  • Gowin multi-boot loader    │
                         │  • SPI signal passthrough     │
                         │  • Configurable timeout       │
                         │  • Auto-boot to 0x100000      │
                         └────────────────────────────────┘
```

## Flash Memory Map

The Tang Primer 20K's flash memory uses Gowin's multi-boot architecture:

```
0x000000 ┌──────────────────────┐
         │  Papilio Tang        │ ← Multi-Boot Loader (boots first)
         │  Bootloader          │   - SPI passthrough logic
         │  (DO NOT OVERWRITE)  │   - Configurable timeout timer
0x0FFFFF └──────────────────────┘   - Auto-boot to 0x100000
0x100000 ┌──────────────────────┐
         │  User FPGA Design    │ ← Default Write Address
         │  Storage Region      │   (Your bitstreams go here)
         │                      │
         │  (.bin files go here)│   Automatically loaded by
         │                      │   bootloader after timeout
         └──────────────────────┘
```

**How Multi-Boot Works**:
1. On power-up, FPGA loads bootloader from address 0x00
2. Bootloader enables SPI passthrough for programming
3. After configurable timeout with no activity, bootloader triggers reconfiguration
4. FPGA reloads from address 0x100000 (your design)

**Important**: Always write FPGA bitstreams to address `0x100000` (1MB) or higher. The bootloader at 0x00-0xFFFFF must never be overwritten, or pesptool will stop working.

## Quick Start

### 0. One-Time Setup: Program the Bootloader

**This step is required once per board before pesptool can be used.**

1. Download the bootloader from [https://github.com/Papilio-Labs/papilio_tang_bootloader](https://github.com/Papilio-Labs/papilio_tang_bootloader)
2. Open the project in Gowin EDA
3. Synthesize and generate the bitstream
4. Program the Tang Primer 20K FPGA using JTAG:
   - Use Gowin Programmer
   - Select "Flash Mode" for permanent installation at address 0x00
   - Connect JTAG adapter to Tang Primer 20K
   - Program the bootloader bitstream to address 0x00

Once the bootloader is programmed to flash at address 0x00, it will automatically load on power-up, enable SPI passthrough for pesptool, then boot to your design at 0x100000 after the timeout.

### 1. Install pesptool

**Option A: Install from GitHub (Recommended)**

```bash
# Using uv (fast)
uv pip install git+https://github.com/Papilio-Labs/pesptool.git

# Or using pip
pip install git+https://github.com/Papilio-Labs/pesptool.git
```

**Option B: Install from Local Source (Development)**

```bash
git clone https://github.com/Papilio-Labs/pesptool.git
cd pesptool

# Using uv
uv pip install --extra-index-url https://dl.espressif.com/pypi -e .

# Or using pip
pip install --extra-index-url https://dl.espressif.com/pypi -e .
```

### 2. Generate FPGA Bitstream

Use Gowin EDA to synthesize your FPGA design. pesptool takes either the default `.fs` bitstream or a `.bin` ("Binary File") export. A `.fs` is packed into the same bytes as the `.bin` before it is written.

### 3. Program the Board

**Simplest Method** (recommended):
```bash
pesptool your_design.fs
```

This automatically:
- Detects the ESP32-S3 chip
- Uses the correct SPI pin configuration (12,9,11,26,10)
- Writes to the safe address `0x100000`
- Protects the bootloader region

### 4. Verify Programming

```bash
pesptool flash-id
```

## Advanced Usage

### Specify Serial Port

Windows:
```bash
pesptool --port COM3 design.bin
```

Linux/macOS:
```bash
pesptool --port /dev/ttyUSB0 design.bin
```

### Explicit Address

```bash
pesptool write-flash 0x100000 design.bin
```

### Multiple Files

```bash
pesptool write-flash 0x100000 design1.bin 0x500000 design2.bin
```

### Custom SPI Pins

If you have a custom hardware configuration:
```bash
pesptool --spi-connection CLK,MISO,MOSI,HD,CS write-flash 0x100000 design.bin
```

Default for Papilio: `12,9,11,26,10`

### Erase Flash Region

Before writing a new bitstream, you may want to erase the old one:
```bash
pesptool erase-region 0x100000 0x400000
```

This erases 4MB starting at address 0x100000.

### Read Chip Information

```bash
# Chip ID
pesptool chip-id

# Flash ID and size
pesptool flash-id

# MAC address
pesptool read-mac
```

## Workflow Integration

### Typical FPGA Development Workflow

1. **Design in Gowin EDA**
   - Create or modify your HDL design
   - Set constraints using Papilio CST files
   - Synthesize and implement

2. **Generate Bitstream**
   - Run Place & Route
   - Use the generated `.fs` file (e.g., `impl/pnr/mydesign.fs`), or a `.bin` export

3. **Program Board**
   ```bash
   pesptool impl/pnr/mydesign.fs
   ```

4. **Test and Iterate**
   - Power cycle or reset the board
   - Bootloader loads from 0x00, waits for timeout
   - FPGA automatically reconfigures from 0x100000 (your design)
   - Repeat from step 1 as needed

### Automated Build Script Example

**Windows PowerShell**:
```powershell
# build_and_program.ps1
Write-Host "Building FPGA design..."
# Add your Gowin EDA build commands here

Write-Host "Programming board..."
pesptool impl\pnr\mydesign.bin

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Programming successful!" -ForegroundColor Green
} else {
    Write-Host "✗ Programming failed!" -ForegroundColor Red
}
```

**Linux/macOS Bash**:
```bash
#!/bin/bash
# build_and_program.sh
echo "Building FPGA design..."
# Add your Gowin EDA build commands here

echo "Programming board..."
pesptool impl/pnr/mydesign.bin

if [ $? -eq 0 ]; then
    echo "✓ Programming successful!"
else
    echo "✗ Programming failed!"
    exit 1
fi
```

## Troubleshooting

### Port Not Found

**Symptom**: `Failed to connect to ESP32-S3`

**Solutions**:
1. Check USB cable is connected
2. Install USB-Serial drivers (CP210x or CH340)
3. Manually specify port: `pesptool --port COM3 design.bin`
4. Try different USB port
5. Check Device Manager (Windows) or `ls /dev/tty*` (Linux/macOS)

### Bootloader Not Programmed

**Symptom**: pesptool connects but fails to communicate with flash

**Solution**: The Tang Primer 20K must have the Papilio Tang Bootloader programmed:
1. Get the bootloader from [https://github.com/Papilio-Labs/papilio_tang_bootloader](https://github.com/Papilio-Labs/papilio_tang_bootloader)
2. Program it via JTAG using Gowin Programmer
3. The bootloader enables SPI passthrough from ESP32 to FPGA flash

### Bootloader Corruption Warning

**Symptom**: Warning about writing to bootloader region

**Solution**: Always use address `0x100000` or higher:
```bash
pesptool write-flash 0x100000 design.bin
```

### SPI Connection Errors

**Symptom**: Failed to communicate with flash

**Solutions**:
1. Verify hardware connections
2. Use default SPI pins: `--spi-connection 12,9,11,26,10`
3. Check board power supply
4. Try slower baud rate: `--baud 115200`

### Permission Denied (Linux/macOS)

**Symptom**: `Permission denied: '/dev/ttyUSB0'`

**Solutions**:
```bash
# Add user to dialout group
sudo usermod -a -G dialout $USER

# Or use sudo (not recommended for regular use)
sudo pesptool --port /dev/ttyUSB0 design.bin

# Log out and back in for group changes to take effect
```

## Pin Configuration Reference

### ESP32-S3 to Tang Primer 20K SPI Connection

| Function | ESP32-S3 GPIO | Tang Primer 20K |
|----------|---------------|-----------------|
| CLK      | GPIO 12       | SPI_CLK         |
| MISO (Q) | GPIO 9        | SPI_MISO        |
| MOSI (D) | GPIO 11       | SPI_MOSI        |
| HD       | GPIO 26       | SPI_HD          |
| CS       | GPIO 10       | SPI_CS          |

These pins are configured as the default in pesptool and match the Papilio Retrocade hardware schematic.

### Other ESP32-S3 Connections

Additional GPIO connections available on the Papilio Retrocade Board (not used for bitstream programming but available for custom firmware):
Resources

- [Papilio Retrocade Hardware](https://github.com/Papilio-Labs/papilio_retrocade_hardware) - Full hardware documentation
- [Papilio Tang Bootloader](https://github.com/Papilio-Labs/papilio_tang_bootloader) - **Required** FPGA bootloader for pesptool
| ESP32_RX    | GPIO (UART)   | UART receive from FPGA     |
| ESP32_TX    | GPIO (UART)   | UART transmit to FPGA      |
| ESP32_GPIO1-13 | Various    | General purpose I/O to FPGA|

See the [Papilio Retrocade Hardware Repository](https://github.com/Papilio-Labs/papilio_retrocade_hardware) for complete pin assignments.

## Design Constraints

When creating FPGA designs for the Papilio Retrocade Board, use the provided CST (constraint) files from the hardware repository: and create a compatible bootloader.

A: The Tang Primer 20K's flash chip is not directly accessible from the ESP32. The bootloader is a simple FPGA design that uses Gowin's multi-boot feature to load at address 0x00 first, then connects (passes through) the ESP32's SPI pins to the flash chip pins inside the FPGA fabric. After a configurable timeout, it boots to your design at 0x100000. Without it, the ESP32 cannot talk to the flash.

**Q: How do I program the bootloader initially?**  
A: The bootloader must be programmed once via JTAG to address 0x00 using a JTAG adapter and Gowin Programmer. After that, pesptool can update your FPGA designs at address 0x100000, and the bootloader will automatically load them after the timeout expires.

**Q: Can I change the timeout duration?**  
A: Yes, the timeout is configurable in the bootloader source code (default is 5 seconds). You can modify the `DELAY_COUNT` parameter in the Verilog source and reprogram the bootloader via JTAG.
A: The bootloader must be programmed once via JTAG using a JTAG adapter and Gowin Programmer. After that, pesptool can update the FPGA design in flash, and the bootloader will load it after the 5-second timeout expires

- **Papilio_Arcade.cst** - Complete pin assignments
- **Papilio_Arcade_SDRAM.cst** - SDRAM only
- **Papilio_Arcade_HDMI.cst** - HDMI only  
- **Papilio_Arcade_ESP32.cst** - ESP32 interface only

## Additional Resources

- [Papilio Retrocade Hardware](https://github.com/Papilio-Labs/papilio_retrocade_hardware) - Full hardware documentation
- [Tang Primer 20K Wiki](https://wiki.sipeed.com/hardware/en/tang/tang-primer-20k/primer-20k.html)
- [Gowin FPGA](https://www.gowinsemi.com/) - FPGA vendor documentation
- [ESP32-S3 Datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf)
- [Original esptool](https://github.com/espressif/esptool) - Upstream documentation

## FAQ

**Q: Can I use this with other Tang Primer boards?**  
A: This tool is configured specifically for the Papilio Retrocade Board's wiring. For other boards, you'll need to adjust the `--spi-connection` parameter to match your hardware.

**Q: What file format should my FPGA bitstream be?**  
A: Use the `.fs` file Gowin EDA generates by default, or a `.bin` ("Binary File") export. pesptool packs a `.fs` (text, one character per bit) into the same bytes as the `.bin` before writing it.

**Q: Will programming erase my existing ESP32-S3 firmware?**  
A: No, as long as you write to address `0x100000` or higher. The bootloader region at `0x0-0xFFFFF` is protected by default.

**Q: What happens when I power cycle the board?**  
A: On power-up, the FPGA loads the bootloader from address 0x00 using Gowin's multi-boot feature. The bootloader enables SPI passthrough and waits for the configured timeout. If no programming activity occurs, it automatically reconfigures the FPGA to load your design from address 0x100000.

**Q: Do I need to generate a .bin file from Gowin EDA?**  
A: No. pesptool accepts the default `.fs` file directly. If you prefer a `.bin`, select the binary format (.bin) in Gowin EDA's "Generate Programming File" options after Place & Route.

**Q: How large can my FPGA bitstream be?**  
A: The Tang Primer 20K typically generates bitstreams under 2MB. The available space from 0x100000 to the end of flash (typically 4MB or 8MB total) provides ample room.

**Q: Can I store multiple bitstreams?**  
A: Yes, write them to different addresses (e.g., 0x100000, 0x500000, 0x900000). However, you'll need custom boot logic to select which one to load.

**Q: Why is it called pesptool instead of esptool?**  
A: To distinguish this Papilio-specific version from the official Espressif esptool and avoid confusion about its modifications.

## Support

For issues specific to:
- **Papilio modifications**: Open an issue on the Papilio-Labs/esptool repository
- **Hardware questions**: See the [Papilio Retrocade Hardware Repository](https://github.com/Papilio-Labs/papilio_retrocade_hardware)
- **Gowin FPGA**: Consult the Gowin EDA documentation
- **ESP32-S3**: Refer to Espressif documentation

## Contributing

Contributions to improve Papilio board support are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Test on actual hardware
4. Submit a pull request with clear description

## License

This tool inherits the GPL-2.0-or-later license from the original esptool project. See [LICENSE](LICENSE) file for details.
