import serial
from datetime import datetime

PORT = 'COM4'
BAUDRATE = 1000000

filename = f"log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
buf = bytearray()

try:
    ser = serial.Serial(PORT, BAUDRATE, timeout=0.005)
    print(f"Listening on {PORT} ({BAUDRATE} 8N1) -> {filename}")
    print("Press Ctrl+C to stop.\n")

    with open(filename, "w", encoding="utf-8") as f:
        while True:
            chunk = ser.read(256)
            if chunk:
                buf.extend(chunk)

            while len(buf) >= 3:
                if buf[0] != 0x0F:
                    buf.pop(0)
                    continue

                total_bytes = buf[1] + 2
                if len(buf) < total_bytes:
                    break

                frame = bytes(buf[:total_bytes])
                del buf[:total_bytes]

                calc_crc = sum(frame[1:-1]) & 0xFF
                crc_status = "OK" if calc_crc == frame[-1] else f"ERR({calc_crc:02X})"
                ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                hex_str = " ".join(f"{b:02X}" for b in frame)

                cmd = frame[2]
                header = ""
                details = ""

                if cmd == 0x01:
                    if len(frame) == 7:
                        header = "Flex>Box [ID Request]"
                        details = "Device identification request"
                    elif len(frame) == 37:
                        header = "Box>Flex response [Device ID]"
                        model = frame[3:7].decode('ascii', errors='replace')
                        serial_no = frame[23:29].decode('ascii', errors='replace')
                        hw_ver = f"{frame[9]}.{frame[10]}"
                        fw_ver = f"{frame[11]}.{frame[12]}"
                        details = f"Model={model}, SN={serial_no}, HW={hw_ver}, FW={fw_ver}"
                    else:
                        header = "CMD:01"

                elif cmd == 0x08 and len(frame) == 57:
                    header = "Flex>Box [Control]"
                    en = f"{frame[7]:02X} {frame[8]:02X}"
                    outs = f"{frame[17]:02X} {frame[18]:02X} {frame[19]:02X}"
                    flag = frame[25]
                    flag_desc = {
                        0x80: "Reset/Park",
                        0x00: "Active",
                        0x81: "Session Pulse (Start/Stop)"
                    }.get(flag, f"0x{flag:02X}")
                    details = f"EN=[{en}] OUT=[{outs}] State={flag_desc}"

                elif cmd == 0x05 and len(frame) == 32:
                    header = "Box>Flex response [Telemetry]"
                    v1 = int.from_bytes(frame[19:21], 'little') / 1000.0
                    v2 = int.from_bytes(frame[21:23], 'little') / 1000.0
                    v3 = int.from_bytes(frame[25:27], 'little') / 1000.0
                    curr_ma = int.from_bytes(frame[23:25], 'little')
                    st = frame[27]
                    st_desc = "Post-Reset" if st == 0x02 else ("Ready" if st == 0x00 else f"0x{st:02X}")
                    details = f"V1={v1:.2f}V, V2={v2:.2f}V, V3={v3:.2f}V, Current={curr_ma}mA, Status={st_desc}"

                else:
                    header = f"Unknown Command [CMD:{cmd:02X}]"
                    details = f"Length={len(frame)}B"

                line = f"[{ts}] {header} [{crc_status}] | {details} | HEX: {hex_str}"
                print(line)
                f.write(line + "
")
                f.flush()

except serial.SerialException as e:
    print(f"COM Port Error: {e}")
except KeyboardInterrupt:
    print(f"\nStopped. Saved to file: {filename}")
finally:
    if 'ser' in locals() and ser.is_open:
        ser.close()
