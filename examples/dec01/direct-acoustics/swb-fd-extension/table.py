"""Regenerate the public three-band Q1 physical envelope lookup from TS 26.443."""
import re
import numpy as np
from observe import STOCK, ROOT
import sys
sys.path.insert(0, str(ROOT/"scripts"))
from evs_direct_fd_bwe import LUT_FILE


def table(source, name, dtype):
    match = re.search(r"\b"+name+r"\s*\[[^\]]+\]\s*=\s*\{([^}]+)\}", source)
    return np.array([x.strip().rstrip("f") for x in match[1].split(",") if x.strip()], dtype)


def make_levels():
    rom = (STOCK/"lib_com/rom_com.c").read_text()
    basop = (STOCK/"lib_com/basop_util.c").read_text()
    cb0 = table(rom,"EnvCdbk11",np.float32).reshape(32,7)[:,None,:3]
    cb1 = table(rom,"EnvCdbk1st",np.float32).reshape(128,3)[None,:,:]
    means = table(rom,"Mean_env",np.float32)[[0,2,4]]
    # Reference swb_bwe_gain_deq(): truncate both Q8 operands independently.
    added = np.clip(((cb0+cb1)*256).astype(np.int64) + (means*256).astype(np.int64),-32768,32767)
    q16 = (added*2*21771) >> 10
    exponent, frac = q16 >> 16, (q16 & 65535) >> 1
    i, a = frac >> 10, frac & 1023
    base = table(basop,"table_pow2",np.int64)
    slope = table(basop,"table_pow2_diff_x32",np.int64)
    # Pow2(13,fraction) interpolates Q15 then performs a rounded 17-bit shift.
    power = ((base[i] << 16) + 2*slope[i]*a + (1 << 16)) >> 17
    left_shift = exponent - 12
    q1 = np.where(left_shift >= 0, power << np.maximum(0,left_shift), power >> np.maximum(0,-left_shift))
    return np.clip(q1,0,32767).astype(np.int16)


if __name__ == "__main__":
    np.savez_compressed(LUT_FILE, q1=make_levels())
