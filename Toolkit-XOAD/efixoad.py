import argparse
import piexif
from PIL import Image
import exifread
import sys
import os
from fractions import Fraction


# ---------------------- Banner ----------------------
def banner():
    print("""
  ███████╗██╗  ██╗██╗███████╗
  ██╔════╝╚██╗██╔╝██║██╔════╝
  █████╗   ╚███╔╝ ██║█████╗  
  ██╔══╝   ██╔██╗ ██║██╔══╝  
  ███████╗██╔╝ ██╗██║███████╗
  ╚══════╝╚═╝  ╚═╝╚═╝╚══════╝

      Team XOAD — EXIF Tool
      --------------------------------
      View | Strip | GPS | Modify
    """)


# ---------------------- EXIF to readable ----------------------
def human_readable_exif(exif_dict):
    lines = []
    for ifd in ("0th", "Exif", "GPS", "1st"):
        if exif_dict.get(ifd):
            lines.append(f"--- {ifd} TAGS ---")
            for tag, value in exif_dict[ifd].items():
                try:
                    name = piexif.TAGS[ifd][tag]["name"]
                except KeyError:
                    name = str(tag)

                if isinstance(value, bytes):
                    try:
                        value = value.decode(errors="ignore")
                    except:
                        value = repr(value)

                lines.append(f"{name}: {value}")
    return "\n".join(lines)


# ---------------------- VIEW ----------------------
def view_exif_with_piexif(path):
    try:
        exif_dict = piexif.load(path)
        print(human_readable_exif(exif_dict))
    except Exception as e:
        print("[!] Could not load EXIF using piexif:", e)


def view_exif_with_exifread(path):
    try:
        with open(path, "rb") as f:
            tags = exifread.process_file(f, details=False)

        if not tags:
            print("No EXIF tags found using exifread.")
            return

        for k, v in tags.items():
            print(f"{k}: {v}")

    except Exception as e:
        print("[!] exifread failed:", e)


# ---------------------- STRIP ----------------------
def strip_exif(path, out_path):
    try:
        img = Image.open(path)
        data = list(img.getdata())
        img_no_exif = Image.new(img.mode, img.size)
        img_no_exif.putdata(data)

        img_no_exif.save(out_path, "JPEG", quality=95)
        print(f"[✓] Stripped EXIF saved → {out_path}")

    except Exception as e:
        print("Error stripping EXIF:", e)


# ---------------------- GPS ----------------------
def _rat_to_float(rat):
    try:
        return float(Fraction(rat[0], rat[1]))
    except:
        try:
            return float(rat)
        except:
            return None


def gps_to_decimal(gps_ifd):
    try:
        lat = gps_ifd.get(piexif.GPSIFD.GPSLatitude)
        lat_ref = gps_ifd.get(piexif.GPSIFD.GPSLatitudeRef)
        lon = gps_ifd.get(piexif.GPSIFD.GPSLongitude)
        lon_ref = gps_ifd.get(piexif.GPSIFD.GPSLongitudeRef)

        if not (lat and lon):
            return None

        lat_deg = _rat_to_float(lat[0])
        lat_min = _rat_to_float(lat[1])
        lat_sec = _rat_to_float(lat[2])

        lon_deg = _rat_to_float(lon[0])
        lon_min = _rat_to_float(lon[1])
        lon_sec = _rat_to_float(lon[2])

        lat_decimal = lat_deg + lat_min / 60 + lat_sec / 3600
        lon_decimal = lon_deg + lon_min / 60 + lon_sec / 3600

        if isinstance(lat_ref, bytes) and lat_ref.decode().upper() == "S":
            lat_decimal *= -1
        if isinstance(lon_ref, bytes) and lon_ref.decode().upper() == "W":
            lon_decimal *= -1

        return lat_decimal, lon_decimal

    except:
        return None


def extract_gps(path):
    try:
        exif_dict = piexif.load(path)
        gps = exif_dict.get("GPS", {})
    except Exception as e:
        print("[!] Can't load EXIF:", e)
        return

    if not gps:
        print("No GPS metadata found.")
        return

    dec = gps_to_decimal(gps)

    if dec:
        print(f"[+] GPS Decimal:\nLatitude:  {dec[0]}\nLongitude: {dec[1]}")
    else:
        print("GPS info found but could not convert. Raw:")
        for k, v in gps.items():
            name = piexif.TAGS["GPS"].get(k, {}).get("name", str(k))
            print(f"{name}: {v}")


# ---------------------- MODIFY ----------------------
def set_basic_exif(path, out_path, make=None, model=None, datetime=None):
    try:
        exif_dict = piexif.load(path)
    except:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}

    zeroth = exif_dict.get("0th", {})
    exif_sub = exif_dict.get("Exif", {})

    if make:
        zeroth[piexif.ImageIFD.Make] = make.encode()
    if model:
        zeroth[piexif.ImageIFD.Model] = model.encode()
    if datetime:
        zeroth[piexif.ImageIFD.DateTime] = datetime.encode()
        exif_sub[piexif.ExifIFD.DateTimeOriginal] = datetime.encode()

    exif_dict["0th"] = zeroth
    exif_dict["Exif"] = exif_sub

    try:
        img = Image.open(path)
        img.save(out_path, "JPEG", exif=piexif.dump(exif_dict))
        print(f"[✓] Updated EXIF saved → {out_path}")
    except Exception as e:
        print("Error saving modified EXIF:", e)


# ---------------------- MAIN ----------------------
def main():
    banner()

    parser = argparse.ArgumentParser(description="EXIF tool — View | Strip | GPS | Modify")
    sub = parser.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("view")
    v.add_argument("file")

    s = sub.add_parser("strip")
    s.add_argument("file")
    s.add_argument("-o", "--out", required=True)

    g = sub.add_parser("gps")
    g.add_argument("file")

    u = sub.add_parser("set")
    u.add_argument("file")
    u.add_argument("--make")
    u.add_argument("--model")
    u.add_argument("--datetime")
    u.add_argument("-o", "--out", required=True)

    args = parser.parse_args()

    if args.cmd == "view":
        print("\n--- piexif ---")
        view_exif_with_piexif(args.file)
        print("\n--- exifread ---")
        view_exif_with_exifread(args.file)

    elif args.cmd == "strip":
        strip_exif(args.file, args.out)

    elif args.cmd == "gps":
        extract_gps(args.file)

    elif args.cmd == "set":
        set_basic_exif(args.file, args.out, args.make, args.model, args.datetime)


if __name__ == "__main__":
    main()
