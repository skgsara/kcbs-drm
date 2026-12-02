/* Hooks for a single offline decoder instance. The passthrough run records
 * native, complete-word gains. Counterfactual runs replay the same four
 * scalars after gain parsing, before excitation and synthesis. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern long frame;  /* decoder.c increments this after decoding each word. */
static int active, source_mode, subframe, tracks;
static int record_stock, keep_direct;
static FILE *mask_file, *vectors, *gains;
static float alternative[64];

static void require(int ok, const char *message)
{
    if (!ok) {
        fprintf(stderr, "Pulse diagnostic: %s\n", message);
        exit(EXIT_FAILURE);
    }
}

static FILE *open_env(const char *name, const char *flags)
{
    const char *path = getenv(name);
    require(path != NULL, name);
    FILE *stream = fopen(path, flags);
    require(stream != NULL, path);
    return stream;
}

void pulse_enter(int mode, int subframe_start)
{
    require(!active, "nested eligible subframes");
    active = (mode & 0xfc) == 0x50 || (mode & 0xfc) == 0x58;
    if (!active) return;

    if (!mask_file) {
        const char *variant = getenv("PULSE_VARIANT");
        require(variant != NULL, "PULSE_VARIANT unset");
        record_stock = strcmp(variant, "stock") == 0;
        keep_direct = strcmp(variant, "keep") == 0;
        require(record_stock || keep_direct || strcmp(variant, "zero") == 0, "unknown variant");
        mask_file = open_env("PULSE_MASK", "rb");
        gains = open_env("PULSE_GAINS", record_stock ? "wb" : "rb");
        if (record_stock) vectors = open_env("PULSE_VECTORS", "wb");
    }

    source_mode = mode;
    subframe = subframe_start / 64;
    require(subframe_start % 64 == 0 && subframe >= 0 && subframe < 4, "subframe out of range");
    require(fseek(mask_file, 4 * frame + subframe, SEEK_SET) == 0, "seek track mask");
    tracks = fgetc(mask_file);
    require(tracks >= 0 && tracks < 16, "read track mask");
}

float *pulse_before_shaping(const float *code)
{
    if (!active) return NULL;
    if (record_stock) {
        int32_t coordinate[3] = {(int32_t) frame, subframe, source_mode};
        require(fwrite(coordinate, sizeof(coordinate), 1, vectors) == 1, "write vector coordinate");
        require(fwrite(code, 64 * sizeof(*code), 1, vectors) == 1, "write stock vector");
        return NULL;
    }

    for (int sample = 0; sample < 64; sample++) {
        int visible = tracks & (1 << (sample % 4));
        alternative[sample] = keep_direct && visible ? code[sample] : 0.0f;
    }
    return alternative;
}

void pulse_after_gain(float *code, float *pitch, float *fixed, float *innovation, float *normalized)
{
    if (!active) return;
    int32_t coordinate[3] = {(int32_t) frame, subframe, source_mode};
    float values[4] = {*pitch, *fixed, *innovation, *normalized};
    if (record_stock) {
        require(fwrite(coordinate, sizeof(coordinate), 1, gains) == 1, "write gain coordinate");
        require(fwrite(values, sizeof(values), 1, gains) == 1, "write stock gains");
    } else {
        int32_t stock_coordinate[3];
        require(fread(stock_coordinate, sizeof(coordinate), 1, gains) == 1, "read gain coordinate");
        require(memcmp(stock_coordinate, coordinate, sizeof(coordinate)) == 0, "mismatched gain coordinate");
        require(fread(values, sizeof(values), 1, gains) == 1, "read stock gains");
        *pitch = values[0];
        *fixed = values[1];
        *innovation = values[2];
        *normalized = values[3];
        memcpy(code, alternative, sizeof(alternative));
    }
    active = 0;
}
