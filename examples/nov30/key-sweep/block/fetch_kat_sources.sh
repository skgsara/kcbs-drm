#!/bin/bash
# Download the independent published test-vector sources used by kat.py into work/key-sweep/block/kat-src.
# These are untrusted data: kat.py only parses them as text.
set -e
D=${1:-work/key-sweep/block/kat-src}
mkdir -p "$D"; cd "$D"
for r in 1321 2144 2202 3713 4231 4269 4357 5830 6229 6234 7693 7801 7836 8891 8998; do
  curl -sf -o rfc$r.txt https://www.rfc-editor.org/rfc/rfc$r.txt
done
B=https://raw.githubusercontent.com/randombit/botan/master/src/tests/data
for f in gost_28147 kuznyechik des blowfish cast128 idea seed camellia sm4 aes; do curl -sf -o botan_$f.vec $B/block/$f.vec; done
for f in sha3 shake sm3 md5 sha1 sha2_32 sha2_64 blake2b blake2s; do curl -sf -o botan_hash_$f.vec $B/hash/$f.vec; done
curl -sf -o cryptopp_tea.txt https://raw.githubusercontent.com/weidai11/cryptopp/master/TestVectors/tea.txt
curl -sf -o schneier_bf_vectors.txt https://www.schneier.com/wp-content/uploads/2015/12/vectors-2.txt
curl -sf -o libgcrypt_basic.c https://raw.githubusercontent.com/gpg/libgcrypt/master/tests/basic.c
curl -sf -o wycheproof_hmac_sm3_test.json https://raw.githubusercontent.com/C2SP/wycheproof/main/testvectors_v1/hmac_sm3_test.json
curl -sfL -o draft-ribose-cfrg-sm4.txt https://www.ietf.org/archive/id/draft-ribose-cfrg-sm4-10.txt
curl -sfL -o draft-sca-cfrg-sm3.txt https://www.ietf.org/archive/id/draft-sca-cfrg-sm3-02.txt
curl -sfL -o fips197-2001.pdf https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf
curl -sfL -o nist_SHA512_224.pdf https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Standards-and-Guidelines/documents/examples/SHA512_224.pdf
