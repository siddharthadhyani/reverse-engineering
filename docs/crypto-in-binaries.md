# Crypto in binaries

The goal is identification: which algorithm, which mode, and where the key comes
from. Breaking a primitive is a research problem; finding that a program compares
an MD5 of the input instead of the input is an afternoon.

## Start from constants, not entropy

High entropy says "compressed or encrypted", nothing more. Algorithm constants are
specific, and they survive because the algorithm needs them.

| Algorithm | Constant | Search bytes |
| --- | --- | --- |
| AES forward S-box | starts `63 7c 77 7b f2 6b 6f c5` | `63 7c 77 7b` |
| AES inverse S-box | starts `52 09 6a d5 30 36 a5 38` | `52 09 6a d5` |
| AES key schedule | Rcon `01 02 04 08 10 20 40 80 1b 36` | `01 02 04 08` |
| SHA-256 | IV `6a09e667 bb67ae85 3c6ef372 a54ff53a` | `6a 09 e6 67` |
| SHA-256 rounds | K `428a2f98 71374491 b5c0fbcf` | `42 8a 2f 98` |
| SHA-1 | IV `67452301 efcdab89 98badcfe 10325476 c3d2e1f0` | `67 45 23 01 ef cd ab 89` |
| MD5 | IV `67452301 efcdab89 98badcfe 10325476` | same first four as SHA-1 |
| SHA-512 | IV `6a09e667f3bcc908 bb67ae8584caa73b` | `6a 09 e6 67 f3 bc c9 08` |
| CRC-32 | reflected polynomial `0xedb88320` | `20 83 b8 ed` |
| ChaCha20 / Salsa20 | sigma `expand 32-byte k` | `65 78 70 61 6e 64 20 33` |
| TEA / XTEA / XXTEA / RC5 | delta `0x9e3779b9` | `b9 79 37 9e` |
| RSA public key | DER `SEQUENCE` + `rsaEncryption` OID | `06 09 2a 86 48 86 f7 0d 01 01 01` |
| Ed25519 key | OID `1.3.101.112` | `06 03 2b 65 70` |
| bcrypt hash | ASCII prefix | `$2a$`, `$2b$`, `$2y$` |
| argon2 hash | ASCII prefix | `$argon2id$` |

```bash
python3 scripts/search_bytes.py sample --hex "63 7c 77 7b" --context 16
python3 scripts/search_bytes.py sample --hex "6a 09 e6 67" --context 16
python3 scripts/strings_extract.py sample --min-length 8 | grep -E '\$2[aby]\$|\$argon2'
```

Two constant mistakes to avoid:

- **MD5 and SHA-1 share their first four IV words.** Search for the fifth SHA-1
  word `c3 d2 e1 f0` to separate them, or look at the round constants.
- **AES tables are often computed, not stored.** A binary with no S-box bytes may
  still be doing AES through the CPU instruction (`aesenc`/`aese`) or a generated
  table. Search for the instruction bytes and for the Rcon table instead.

## Library fingerprints

Most binaries do not implement crypto; they link it. Naming the library names the
algorithms and gives you the exact API to breakpoint.

| Fingerprint | Library |
| --- | --- |
| `OpenSSL 3.` / `OpenSSL 1.1.1` strings, `EVP_EncryptInit` | OpenSSL |
| `mbedtls_` symbols, `mbedtls_ssl_` error strings | Mbed TLS |
| `crypto_secretbox`, `crypto_sign` | libsodium |
| `BCryptEncrypt`, `BCryptGenRandom` | Windows CNG |
| `CryptEncrypt`, `CryptGenKey` | Windows CryptoAPI (legacy) |
| `CCCrypt`, `CC_SHA256`, `SecRandomCopyBytes` | Apple CommonCrypto / Security |
| `javax/crypto/Cipher`, `MessageDigest` | Java JCA |
| `System.Security.Cryptography`, `RijndaelManaged` | .NET |
| `aesenc`, `aesdec`, `pclmulqdq` | AES-NI / carry-less multiply, often GHASH |
| `aese`, `aesd`, `pmull` | ARMv8 crypto extensions |

A stripped binary that imports nothing but still has `aesenc` in `.text` is doing
its own crypto, which is worth reading closely: hand-rolled modes make mistakes.

## Recover the mode from behaviour

| Property | Implication |
| --- | --- |
| ciphertext length is a multiple of 16 with no expansion | ECB or CBC with padding |
| ciphertext length equals plaintext length | CTR, CFB, OFB, or XTS |
| ciphertext length equals plaintext + 16 | GCM or CCM (authentication tag) |
| identical plaintext blocks produce identical ciphertext blocks | ECB |
| two encryptions of the same input differ | IV or nonce in use |
| one bit changed in the plaintext changes one block only | ECB |
| a 16-byte value stored per message and mixed in first | explicit IV |

A quick ECB test: encrypt a long run of one repeated character (or a payload with
repeated 16-byte blocks) and look for repeated ciphertext blocks with
`scripts/byte_histogram.py` or `xxd`. If the pattern survives, it is ECB, and the
program is leaking structure regardless of key strength.

## Where the key comes from

| Source | What to look for |
| --- | --- |
| hardcoded bytes in `.rodata` | a 16/24/32-byte run near the cipher call, often not aligned |
| string key passed to a KDF | `EVP_BytesToKey`, `PKCS5_PBKDF2_HMAC`, `bcrypt_pbkdf` |
| key derived from a passphrase | same algorithm as the KDF, so reproduce it and test |
| key stored in a config or registry value | strings and file paths near the loader |
| key wrapped by a device key | platform keychain calls (`SecItemCopyMatching`, DPAPI) |
| key never present | white-box crypto, or the key is fetched at runtime |

For a hardcoded key, the fastest confirmation is to reproduce the algorithm in
Python and encrypt a known plaintext until the output matches bytes from the
binary or from the wire. `hashlib` and `cryptography` are enough for both.

Keys also hide in high-entropy constants that do not look like tables: a 32-byte
blob with no references from `.text` is suspicious, and a single function that
loads it immediately before calling an imported crypto function is conclusive.

## Hand-rolled crypto

Look for these shapes, which are common in obfuscation and licensing code:

- **XOR loops.** A loop over the buffer with `xor` and a fixed byte or a repeating
  key. Single-byte keys fall to frequency analysis; repeating keys to
  `xortool` or an index-of-coincidence estimate of the period.
- **RC4 KSA.** A 256-iteration loop with a swap using `i`, `j` and `% 256`. The
  arithmetical signature is hard to hide: detect the loop count and the swap.
- **TEA/XTEA.** The `0x9e3779b9` delta added 32 times, with shifts by 4 and 5.
- **Custom Feistel networks.** Even/odd halves, a round function, a fixed round
  count. Read the round count and the round function; the rest is mechanical.
- **Base64 as "encryption".** An alphabet table in `.rodata` and a loop over
  3-byte groups is encoding, not protection. Decode it and move on.

None of these are broken by guessing from a disassembly alone. Reproduce the
transform, run it on the observed input, and compare to the observed output. The
match is the proof.

## White-box and heavy obfuscation

A white-box implementation replaces the key with a large key-dependent lookup
table so that no single key exists in memory. The tells:

- `.rodata` sections in the tens of kilobytes, mostly high entropy, referenced by
  a small number of functions.
- Table lookups that dominate the function body, with the cipher structure barely
  visible.
- Heavy mixing of the table with input before and after each round.

This is a different problem: you analyse the table, not the key. Record it as a
finding and move to the surrounding protocol or licence logic, which is usually
weaker than the cipher.

## Verification and ethics

- Reproducing the transform in Python and matching the output is the only proof
  that you identified it correctly.
- Record the library and version string; behaviour differs across OpenSSL major
  versions and across padding defaults.
- A key recovered from software you do not own is not automatically usable. Read
  `ethics-and-legal.md` before acting on it.
