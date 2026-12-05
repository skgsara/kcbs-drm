/*  H3 decoder hook (development build, not part of the EVS reference).
 *
 *  Implements the "H3 decoder-hook specification" of the HQ music consult memo (commit a7dbee1):
 *  an H3 frame is a stock concealed frame whose aliased time-domain frame (t_audio_q after hq_ecu())
 *  is replaced. The word reaches the hook through a side file; all parsing runs on a snapshot of the
 *  decoder state that is restored afterwards.
 *
 *  Environment:
 *    H3_SIDE             side file: fixed 38-byte records {uint32 LE frame_index, uint8 mode, uint8 word[33]}.
 *                        frame_index is the 0-based G.192 frame counter of the decoder main loop.
 *                        mode 0 off, 1 h3, 2 plc_gain, 3 h3_noise, 4 oracle (test), 5 pass-through (test).
 *    H3_LOG              CSV, one row per hooked frame (a lost HQ frame with a side record of mode != 0):
 *                        frame_index,mode,eligible,reason,class,ptr_after_flags,bit_budget_after_alloc,
 *                        n_bands_floored,plc_gain_g,ph_ecu_active,last_fec,ptr_end
 *    H3_ROLE1_PTR_LIMIT  pointer-after-flags eligibility limit for modes 1-3 (default 128, 0 = no limit)
 *    H3_ORACLE_CHECK=1   test T2 on good frames whose side record has mode 4
 *    H3_T1_CHECK=1       test T1: the transform of steps 1 and 9 (h3_dct4) and stock edct() on random
 *                        vectors, on lost frames and on good frames (edct( wtda_audio ) against t_audio_q)
 *    H3_T4=1             test T4: in mode 1, C := the oracle's core spectrum (lost frames with a mode-1
 *                        record; and good frames with a mode-1 record, log only). H3_T4_SRC=org uses the
 *                        spectrum before noise injection instead of after.
 *    H3_T6=1             test T6: E[k] := S[k]
 *    H3_E_EP=1           E[k] := Ep[k] (fixed point) instead of 2^band_energy[k] (comparison only)
 *    H3_NOISE_SEED       mode 3 seed (default 12345); the per-frame seed also depends on the frame index
 *    H3_TESTLOG          file for test rows (T1R/T1L/T1G/T2/T2SKIP/T4/T4S/T4X); default stderr
 *    H3_ASSERT_SOFT=1    log a failed 264 assert and fall back to stock concealment instead of abort()
 *    H3_T5_CTRL=1        test T5 control: mode 5 multiplies t_audio_q by (1 + FLT_EPSILON) instead of the
 *                        round trip (shows how far the decoder spreads a perturbation of float size)
 *    H3_T5_EDCT=1        test T5 comparison: mode 5 does the round trip with the stock float edct()
 *
 *  Transform. Steps 1 and 9 use h3_dct4(), the orthonormal DCT-IV of length 640 in double precision,
 *  y[k] = sqrt(2/N) sum_n x[n] cos( pi (2n+1)(2k+1) / (4N) ). That is the transform stock edct()
 *  computes in float (test T1). Its round trip is exact to about 1e-15, so mode 5 returns the stock
 *  frame to the last bit; the float edct() round trip perturbs the frame by about 2e-7 relative,
 *  which the decoder amplifies to more than 1 LSB (test T5, H3_T5_EDCT and H3_T5_CTRL).
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>
#include "options.h"
#include "cnst.h"
#include "prot.h"
#include "rom_com.h"
#include "stl.h"
#include "h3_hook.h"

extern long frame;

typedef struct
{
    unsigned char present, mode;
    unsigned char word[33];
} H3Rec;

static int h3_inited = 0;
static H3Rec *h3_rec = NULL;
static long h3_nrec = 0;
static FILE *h3_log = NULL;
static FILE *h3_tlog = NULL;
static int h3_oracle_check = 0, h3_ptr_limit = 128, h3_t1 = 0, h3_t4 = 0, h3_t4_org = 0, h3_t6 = 0, h3_soft = 0, h3_t5ctrl = 0;
static int h3_e_ep = 0, h3_t5edct = 0;
static unsigned int h3_seed = 12345u;

static Decoder_State h3_sv;               /* snapshot (too large for the stack) */
static Flag h3_sv_overflow, h3_sv_carry;  /* BASOP globals */

static const char *h3_reason_name[H3R_NREASON] =
{
    "ok", "octet", "config", "transient", "hvq", "range", "budget_pre", "budget_post", "ber", "ptr_limit", "length", "assert264"
};

static void h3_t1_random( void );

static long h3_envlong( const char *name, long def )
{
    const char *s = getenv( name );
    return ( s != NULL && *s ) ? strtol( s, NULL, 0 ) : def;
}

static void h3_close( void )
{
    if( h3_log != NULL )
    {
        fclose( h3_log );
        h3_log = NULL;
    }
    if( h3_tlog != NULL && h3_tlog != stderr )
    {
        fclose( h3_tlog );
        h3_tlog = NULL;
    }
}

static void h3_init( void )
{
    const char *p;
    if( h3_inited )
    {
        return;
    }
    h3_inited = 1;

    p = getenv( "H3_SIDE" );
    if( p != NULL && *p )
    {
        FILE *f = fopen( p, "rb" );
        unsigned char b[38];
        size_t n;
        if( f == NULL )
        {
            fprintf( stderr, "H3: cannot open H3_SIDE %s\n", p );
            exit( -1 );
        }
        while( ( n = fread( b, 1, 38, f ) ) == 38 )
        {
            long fi = (long)( (unsigned long)b[0] | ( (unsigned long)b[1] << 8 ) | ( (unsigned long)b[2] << 16 ) | ( (unsigned long)b[3] << 24 ) );
            if( b[4] > 5 )
            {
                fprintf( stderr, "H3: bad mode %d for frame %ld\n", (int)b[4], fi );
                exit( -1 );
            }
            if( fi >= h3_nrec )
            {
                long m = h3_nrec ? h3_nrec : 4096;
                while( m <= fi )
                {
                    m *= 2;
                }
                h3_rec = (H3Rec *) realloc( h3_rec, (size_t)m * sizeof( H3Rec ) );
                if( h3_rec == NULL )
                {
                    fprintf( stderr, "H3: out of memory\n" );
                    exit( -1 );
                }
                memset( h3_rec + h3_nrec, 0, (size_t)( m - h3_nrec ) * sizeof( H3Rec ) );
                h3_nrec = m;
            }
            h3_rec[fi].present = 1;
            h3_rec[fi].mode = b[4];
            memcpy( h3_rec[fi].word, b + 5, 33 );
        }
        if( n != 0 )
        {
            fprintf( stderr, "H3: H3_SIDE has a partial record\n" );
            exit( -1 );
        }
        fclose( f );
    }

    p = getenv( "H3_LOG" );
    if( p != NULL && *p )
    {
        h3_log = fopen( p, "w" );
        if( h3_log == NULL )
        {
            fprintf( stderr, "H3: cannot open H3_LOG %s\n", p );
            exit( -1 );
        }
        fprintf( h3_log, "frame_index,mode,eligible,reason,class,ptr_after_flags,bit_budget_after_alloc,n_bands_floored,"
                 "plc_gain_g,ph_ecu_active,last_fec,ptr_end\n" );
    }
    p = getenv( "H3_TESTLOG" );
    h3_tlog = stderr;
    if( p != NULL && *p )
    {
        h3_tlog = fopen( p, "w" );
        if( h3_tlog == NULL )
        {
            fprintf( stderr, "H3: cannot open H3_TESTLOG %s\n", p );
            exit( -1 );
        }
    }
    h3_oracle_check = (int) h3_envlong( "H3_ORACLE_CHECK", 0 );
    h3_ptr_limit = (int) h3_envlong( "H3_ROLE1_PTR_LIMIT", 128 );
    h3_t1 = (int) h3_envlong( "H3_T1_CHECK", 0 );
    h3_t4 = (int) h3_envlong( "H3_T4", 0 );
    p = getenv( "H3_T4_SRC" );
    h3_t4_org = ( p != NULL && strcmp( p, "org" ) == 0 );
    h3_t6 = (int) h3_envlong( "H3_T6", 0 );
    h3_soft = (int) h3_envlong( "H3_ASSERT_SOFT", 0 );
    h3_t5ctrl = (int) h3_envlong( "H3_T5_CTRL", 0 );
    h3_t5edct = (int) h3_envlong( "H3_T5_EDCT", 0 );
    h3_e_ep = (int) h3_envlong( "H3_E_EP", 0 );
    h3_seed = (unsigned int) h3_envlong( "H3_NOISE_SEED", 12345 );
    atexit( h3_close );
    if( h3_t1 )
    {
        h3_t1_random();
    }
}

static const H3Rec *h3_get( long fi )
{
    h3_init();
    if( fi < 0 || fi >= h3_nrec || !h3_rec[fi].present )
    {
        return NULL;
    }
    return &h3_rec[fi];
}

static void h3_ctx_init( H3Ctx *h, int mode )
{
    memset( h, 0, sizeof( H3Ctx ) );
    h->mode = mode;
    h->reason = H3R_OK;
    h->clas = -1;
    h->bands = h->length = -1;
    h->ptr_after_env = h->ptr_after_flags = -1;
    h->bit_budget_pre = h->bit_budget_after_alloc = h->ngq_bits = -1;
    h->n_bands_floored = -1;
    h->ptr_end = -1;
    h->ptr_limit = ( mode >= 1 && mode <= 3 ) ? h3_ptr_limit : 0;
    h->e_from_s = h3_t6;
    h->use_ep = h3_e_ep;
}

static void h3_set_bits( Decoder_State *st, const unsigned char *word )
{
    int b;
    for( b = 0; b < H3_NBITS; b++ )
    {
        st->bit_stream[b] = (unsigned short)( ( word[b >> 3] >> ( 7 - ( b & 7 ) ) ) & 1 );
    }
    for( b = H3_NBITS; b < H3_NBITS + 16; b++ )
    {
        st->bit_stream[b] = 0;    /* read_indices() appends two zero bytes */
    }
}

static int h3_bits_match( const Decoder_State *st, const unsigned char *word )
{
    int b;
    for( b = 0; b < H3_NBITS; b++ )
    {
        if( st->bit_stream[b] != (unsigned short)( ( word[b >> 3] >> ( 7 - ( b & 7 ) ) ) & 1 ) )
        {
            return 0;
        }
    }
    return 1;
}

/* steps 2, 3-7 (inside hq_lr_dec_h3) and 8: snapshot, parse on the side word, restore */
static void h3_parse( Decoder_State *st, H3Ctx *h, const unsigned char *word, const short inner_frame )
{
    float yout[L_FRAME48k];
    short is_tr = 0;

    memcpy( &h3_sv, st, sizeof( Decoder_State ) );
    h3_sv_overflow = Overflow;
    h3_sv_carry = Carry;

    h3_set_bits( st, word );
    st->next_bit_pos = 7;
    st->bfi = 0;
    st->BER_detect = 0;

    set_f( yout, 0.0f, L_FRAME48k );
    hq_lr_dec_h3( st, h, yout, inner_frame, (short)( H3_NBITS - 7 ), &is_tr );
    if( h->mode == 4 )
    {
        mvr2r( yout, h->y2, inner_frame );   /* every exit of the stock body writes yout[0..inner_frame) */
    }

    memcpy( st, &h3_sv, sizeof( Decoder_State ) );
    Overflow = h3_sv_overflow;
    Carry = h3_sv_carry;
}

/* step 5: rescale (modes 1-3); called from hq_lr_dec_h3 with the original band tables */
void h3_rescale( H3Ctx *h, float y2[], const short band_start[], const short band_end[], const short bands )
{
    short k, i;
    unsigned int rs = h->seed ? h->seed : 1u;

    h->n_bands_floored = 0;
    for( k = 0; k < bands; k++ )
    {
        double acc = 0.0, e, fl, den;
        h->band_start[k] = band_start[k];
        h->band_end[k] = band_end[k];
        for( i = band_start[k]; i <= band_end[k]; i++ )
        {
            acc += (double) h->C[i] * (double) h->C[i];
        }
        h->S[k] = (float) acc;
        if( h->e_from_s )
        {
            h->E[k] = h->S[k];
        }
        e = (double) h->E[k];
        fl = (double)( 1e-3f * h->E[k] );
        den = ( (double) h->S[k] > fl ) ? (double) h->S[k] : fl;
        if( (double) h->S[k] < fl )
        {
            h->n_bands_floored++;
        }
        h->g[k] = ( den > 0.0 ) ? (float) sqrt( e / den ) : 0.0f;
        for( i = band_start[k]; i <= band_end[k]; i++ )
        {
            if( h->mode == 3 )
            {
                rs ^= rs << 13;
                rs ^= rs >> 17;
                rs ^= rs << 5;
                y2[i] = h->g[k] * (float) fabs( h->C[i] ) * ( ( rs & 1u ) ? 1.0f : -1.0f );
            }
            else
            {
                y2[i] = h->g[k] * h->C[i];
            }
        }
    }
}

/* step 10: one broadband gain from the same E and S */
static float h3_plc_gain( const H3Ctx *h )
{
    double se = 0.0, ss = 0.0, den;
    int k;
    for( k = 0; k < h->bands; k++ )
    {
        se += (double) h->E[k];
        ss += (double) h->S[k];
    }
    den = ( ss > 1e-3 * se ) ? ss : 1e-3 * se;
    return ( den > 0.0 ) ? (float) sqrt( se / den ) : 1.0f;
}

static double h3_energy( const float *x, int a, int b )
{
    double s = 0.0;
    int i;
    for( i = a; i <= b; i++ )
    {
        s += (double) x[i] * (double) x[i];
    }
    return s;
}

static void h3_t4_log( char where, const H3Ctx *o, const H3Ctx *h1 )
{
    int k;
    double num = 0.0, err = 0.0;
    for( k = 0; k < h1->bands; k++ )
    {
        int a = h1->band_start[k], b = h1->band_end[k];
        double gdb = ( h1->g[k] > 0.0f ) ? 20.0 * log10( (double) h1->g[k] ) : -999.0;
        fprintf( h3_tlog, "T4,%c,%ld,%d,%d,%d,%d,%d,%.9g,%.9g,%.6f,%.9g,%.9g,%.9g,%.9g,%.9g\n", where, frame, h1->clas, k, a, b,
                 o->npulses[k], h1->E[k], h1->S[k], gdb, h3_energy( o->core_pre, a, b ), h3_energy( o->core_org, a, b ),
                 h3_energy( o->core_ni, a, b ), pow( 2.0, (double) o->band_energy[k] ), o->Ep[k] );
    }
    for( k = 0; k < H3_NBIN; k++ )
    {
        num += (double) o->y2[k] * o->y2[k];
        err += (double)( h1->y2[k] - o->y2[k] ) * ( h1->y2[k] - o->y2[k] );
    }
    fprintf( h3_tlog, "T4S,%c,%ld,%d,%.6f\n", where, frame, h1->clas, ( err > 0.0 ) ? 10.0 * log10( num / err ) : 999.0 );
}

/* T4: oracle capture on the snapshot; on success the chosen core spectrum is copied to Cbuf */
static int h3_t4_oracle( Decoder_State *st, H3Ctx *o, const unsigned char *word, const short inner_frame, float *Cbuf )
{
    int i;
    h3_ctx_init( o, 4 );
    o->capture = 1;
    h3_parse( st, o, word, inner_frame );
    if( o->reason != H3R_OK || ( o->clas != HQ_NORMAL && o->clas != HQ_HARMONIC ) || o->ptr_end != H3_NBITS )
    {
        fprintf( h3_tlog, "T4X,%ld,%d,%s,%d\n", frame, o->clas, h3_reason_name[o->reason], o->ptr_end );
        return 0;
    }
    for( i = 0; i < H3_NFR; i++ )
    {
        Cbuf[i] = ( i < H3_NBIN ) ? ( h3_t4_org ? o->core_org[i] : o->core_ni[i] ) : 0.0f;
    }
    return 1;
}

static void h3_logrow( const H3Ctx *h, int mode, int eligible, float plc_g, const Decoder_State *st )
{
    if( h3_log == NULL )
    {
        return;
    }
    fprintf( h3_log, "%ld,%d,%d,%s,%d,%d,%d,%d,%.9g,%d,%d,%d\n", frame, mode, eligible, h3_reason_name[h->reason], h->clas,
             h->ptr_after_flags, h->bit_budget_after_alloc, h->n_bands_floored, plc_g, (int) st->ph_ecu_active,
             (int) st->last_fec, h->ptr_end );
}

static double h3_relerr( const float *a, const float *ref, int n )
{
    double num = 0.0, den = 0.0;
    int i;
    for( i = 0; i < n; i++ )
    {
        num += (double)( a[i] - ref[i] ) * ( a[i] - ref[i] );
        den += (double) ref[i] * ref[i];
    }
    return ( den > 0.0 ) ? sqrt( num / den ) : ( num > 0.0 ? 1e30 : 0.0 );
}

/* orthonormal DCT-IV, length H3_NFR, double precision (steps 1 and 9) */
static double *h3_tab = NULL;

static void h3_dct4( const double x[], double y[] )
{
    int k, n;
    if( h3_tab == NULL )
    {
        h3_tab = (double *) malloc( sizeof( double ) * H3_NFR * H3_NFR );
        if( h3_tab == NULL )
        {
            fprintf( stderr, "H3: out of memory\n" );
            exit( -1 );
        }
        for( k = 0; k < H3_NFR; k++ )
        {
            for( n = 0; n < H3_NFR; n++ )
            {
                long m = ( (long)( 2 * n + 1 ) * (long)( 2 * k + 1 ) ) % ( 8L * H3_NFR );   /* exact argument reduction */
                h3_tab[k * H3_NFR + n] = sqrt( 2.0 / H3_NFR ) * cos( 3.14159265358979323846 * (double) m / ( 4.0 * H3_NFR ) );
            }
        }
    }
    for( k = 0; k < H3_NFR; k++ )
    {
        const double *c = h3_tab + k * H3_NFR;
        double acc = 0.0;
        for( n = 0; n < H3_NFR; n++ )
        {
            acc += c[n] * x[n];
        }
        y[k] = acc;
    }
}

/* float frame -> double coefficients */
static void h3_fwd( const float x[], double X[] )
{
    double xd[H3_NFR];
    int i;
    for( i = 0; i < H3_NFR; i++ )
    {
        xd[i] = (double) x[i];
    }
    h3_dct4( xd, X );
}

/* double coefficients -> float frame */
static void h3_inv( const double Z[], float x[] )
{
    double zd[H3_NFR];
    int i;
    h3_dct4( Z, zd );
    for( i = 0; i < H3_NFR; i++ )
    {
        x[i] = (float) zd[i];
    }
}

static double h3_relerr_d( const double *a, const double *ref, int n )
{
    double num = 0.0, den = 0.0;
    int i;
    for( i = 0; i < n; i++ )
    {
        num += ( a[i] - ref[i] ) * ( a[i] - ref[i] );
        den += ref[i] * ref[i];
    }
    return ( den > 0.0 ) ? sqrt( num / den ) : ( num > 0.0 ? 1e30 : 0.0 );
}

/* T1 measures on one frame x: stock edct() round trip, h3_dct4() round trip, h3_dct4() against edct(),
   and the number of samples the h3 round trip (cast to float) does not return exactly */
static void h3_t1_measure( const float x[], double *rt_edct, double *norm_edct, double *rt_h3, double *h3_vs_edct, int *n_inexact )
{
    float y[H3_NFR], z[H3_NFR], zf[H3_NFR];
    double xd[H3_NFR], Y[H3_NFR], yd[H3_NFR], Zd[H3_NFR];
    int i;
    edct( x, y, H3_NFR );
    edct( y, z, H3_NFR );
    *rt_edct = h3_relerr( z, x, H3_NFR );
    *norm_edct = sqrt( h3_energy( y, 0, H3_NFR - 1 ) / h3_energy( x, 0, H3_NFR - 1 ) );
    for( i = 0; i < H3_NFR; i++ )
    {
        xd[i] = (double) x[i];
        yd[i] = (double) y[i];
    }
    h3_dct4( xd, Y );
    h3_dct4( Y, Zd );
    *rt_h3 = h3_relerr_d( Zd, xd, H3_NFR );
    *h3_vs_edct = h3_relerr_d( yd, Y, H3_NFR );
    *n_inexact = 0;
    for( i = 0; i < H3_NFR; i++ )
    {
        zf[i] = (float) Zd[i];
        *n_inexact += ( zf[i] != x[i] );
    }
}

/* T1 on random vectors (once, at initialisation) */
static void h3_t1_random( void )
{
    unsigned int s = 987654321u;
    float x[H3_NFR];
    double a, b, c, d;
    int n, i, ni;
    for( n = 0; n < 32; n++ )
    {
        for( i = 0; i < H3_NFR; i++ )
        {
            double u1, u2;
            s ^= s << 13;
            s ^= s >> 17;
            s ^= s << 5;
            u1 = ( (double) s + 1.0 ) / 4294967297.0;
            s ^= s << 13;
            s ^= s >> 17;
            s ^= s << 5;
            u2 = (double) s / 4294967296.0;
            x[i] = (float)( 1000.0 * sqrt( -2.0 * log( u1 ) ) * cos( 6.283185307179586 * u2 ) );
        }
        h3_t1_measure( x, &a, &b, &c, &d, &ni );
        fprintf( h3_tlog, "T1R,%d,%.9g,%.9g,%.9g,%.9g,%d\n", n, a, b, c, d, ni );
    }
}

/*--------------------------------------------------------------------------
 * h3_apply(): hq_core_dec() lost-frame branch, directly after hq_ecu()
 *--------------------------------------------------------------------------*/

void h3_apply( Decoder_State *st, float t_audio_q[], const short output_frame, const short inner_frame )
{
    static H3Ctx h, ho;
    const H3Rec *r;
    float X[L_FRAME48k], Z[L_FRAME48k], Cbuf[L_FRAME48k];
    double Xd[H3_NFR], Zd[H3_NFR];
    float plc_g = -1.0f;
    int i, mode, t4ok = 0;

    h3_init();
    if( h3_t1 && output_frame == H3_NFR )
    {
        double a, b, c, d;
        int ni;
        h3_t1_measure( t_audio_q, &a, &b, &c, &d, &ni );
        fprintf( h3_tlog, "T1L,%ld,%.9g,%.9g,%.9g,%.9g,%d\n", frame, a, sqrt( h3_energy( t_audio_q, 0, H3_NFR - 1 ) ), c, d, ni );
    }

    r = h3_get( frame );
    if( r == NULL || r->mode == 0 )
    {
        return;
    }
    mode = r->mode;
    h3_ctx_init( &h, mode );

    if( mode == 5 )
    {
        /* pass-through: steps 1 and 9, y2 = C below bin 568 and the original X above */
        if( output_frame != H3_NFR )
        {
            h.reason = H3R_CONFIG;
            h3_logrow( &h, mode, 0, plc_g, st );
            return;
        }
        if( h3_t5ctrl )
        {
            for( i = 0; i < H3_NFR; i++ )
            {
                t_audio_q[i] *= ( 1.0f + FLT_EPSILON );
            }
        }
        else if( h3_t5edct )
        {
            edct( t_audio_q, X, H3_NFR );
            for( i = 0; i < H3_NFR; i++ )
            {
                Z[i] = ( i < H3_NBIN ) ? 2.0f * ( 0.5f * X[i] ) : X[i];
            }
            edct( Z, t_audio_q, H3_NFR );
        }
        else
        {
            h3_fwd( t_audio_q, Xd );
            for( i = 0; i < H3_NFR; i++ )
            {
                Zd[i] = ( i < H3_NBIN ) ? 2.0 * ( 0.5 * Xd[i] ) : Xd[i];
            }
            h3_inv( Zd, t_audio_q );
        }
        h3_logrow( &h, mode, 1, plc_g, st );
        return;
    }

    /* eligibility 1: the word's mode octet */
    if( r->word[0] != 0xF8 && r->word[0] != 0xF9 )
    {
        h.reason = H3R_OCTET;
        h3_logrow( &h, mode, 0, plc_g, st );
        return;
    }
    /* eligibility 2 holds by construction (this branch); check the configuration the parse relies on */
    if( output_frame != H3_NFR || inner_frame != H3_NFR || st->bwidth != SWB || st->core != HQ_CORE || st->codec_mode != MODE1 ||
            st->core_brate != HQ_13k20 || st->total_brate != HQ_13k20 )
    {
        h.reason = H3R_CONFIG;
        h3_logrow( &h, mode, 0, plc_g, st );
        return;
    }

    /* step 1: coefficients of the concealment frame, nominal level */
    h3_fwd( t_audio_q, Xd );
    for( i = 0; i < H3_NFR; i++ )
    {
        Cbuf[i] = ( i < H3_NBIN ) ? (float)( 0.5 * Xd[i] ) : 0.0f;
    }

    if( mode == 1 && h3_t4 )
    {
        t4ok = h3_t4_oracle( st, &ho, r->word, inner_frame, Cbuf );
    }

    /* steps 2-8 */
    h.C = Cbuf;
    h.seed = h3_seed ^ (unsigned int)( (unsigned long) frame * 2654435761ul );
    h3_parse( st, &h, r->word, inner_frame );

    if( h.reason == H3R_OK && h.clas != HQ_NORMAL && h.clas != HQ_HARMONIC )
    {
        h.reason = ( h.clas == HQ_TRANSIENT ) ? H3R_TRANSIENT : H3R_HVQ;   /* mode 4 parses every class */
    }
    if( h.reason == H3R_OK && h.length != H3_NBIN )
    {
        h.reason = H3R_LENGTH;
    }
    if( h.reason == H3R_OK && h.ptr_end != H3_NBITS )
    {
        /* step 6 assert: an identity of the parse arithmetic, a failure is a plumbing bug */
        fprintf( stderr, "H3 ASSERT next_bit_pos == 264 failed: %d (frame %ld, mode %d, class %d)\n", h.ptr_end, frame, mode, h.clas );
        h.reason = H3R_ASSERT264;
        h3_logrow( &h, mode, 0, plc_g, st );
        if( h3_log != NULL )
        {
            fflush( h3_log );
        }
        if( !h3_soft )
        {
            abort();
        }
        return;
    }
    if( h.reason != H3R_OK )
    {
        h3_logrow( &h, mode, 0, plc_g, st );
        return;
    }

    if( mode >= 1 && mode <= 3 )
    {
        plc_g = h3_plc_gain( &h );
    }

    if( mode == 2 )
    {
        /* step 10: one gain on the stock frame (aliased time domain) */
        for( i = 0; i < output_frame; i++ )
        {
            t_audio_q[i] *= plc_g;
        }
    }
    else
    {
        /* step 9: back to the time domain, bins from 568 up zero */
        for( i = 0; i < H3_NFR; i++ )
        {
            Zd[i] = ( i < H3_NBIN ) ? 2.0 * (double) h.y2[i] : 0.0;
        }
        h3_inv( Zd, t_audio_q );
    }

    if( t4ok )
    {
        h3_t4_log( 'L', &ho, &h );
    }
    h3_logrow( &h, mode, 1, plc_g, st );
}

/*--------------------------------------------------------------------------
 * Good-frame checks (T2, T4 'G'): around the stock hq_lr_dec() call
 *--------------------------------------------------------------------------*/

static H3Ctx hg_o, hg_1;
static int hg_pending = 0, hg_bits = 0;

void h3_good_pre( Decoder_State *st, const short inner_frame, const short num_bits, const short core_switching_flag )
{
    const H3Rec *r;
    float Cbuf[L_FRAME48k];

    hg_pending = 0;
    h3_init();
    if( !h3_oracle_check && !h3_t4 )
    {
        return;
    }
    r = h3_get( frame );
    if( r == NULL || !( ( r->mode == 4 && h3_oracle_check ) || ( r->mode == 1 && h3_t4 ) ) )
    {
        return;
    }
    if( core_switching_flag || ( r->word[0] != 0xF8 && r->word[0] != 0xF9 ) || st->next_bit_pos != 7 || num_bits != H3_NBITS - 7 ||
            inner_frame != H3_NFR || st->bwidth != SWB || st->core_brate != HQ_13k20 || st->total_brate != HQ_13k20 )
    {
        fprintf( h3_tlog, "T2SKIP,%ld,%d,%d,%d,%d\n", frame, (int) r->word[0], (int) core_switching_flag, (int) st->next_bit_pos, (int) num_bits );
        return;
    }
    hg_bits = h3_bits_match( st, r->word );

    if( r->mode == 4 )
    {
        h3_ctx_init( &hg_o, 4 );
        h3_parse( st, &hg_o, r->word, inner_frame );
        hg_pending = 1;
    }
    else
    {
        if( h3_t4_oracle( st, &hg_o, r->word, inner_frame, Cbuf ) )
        {
            h3_ctx_init( &hg_1, 1 );
            hg_1.ptr_limit = 0;           /* a good frame: the full word is known */
            hg_1.C = Cbuf;
            h3_parse( st, &hg_1, r->word, inner_frame );
            if( hg_1.reason == H3R_OK && hg_1.ptr_end == H3_NBITS )
            {
                h3_t4_log( 'G', &hg_o, &hg_1 );
            }
            else
            {
                fprintf( h3_tlog, "T4X,%ld,%d,%s,%d\n", frame, hg_1.clas, h3_reason_name[hg_1.reason], hg_1.ptr_end );
            }
        }
    }
}

void h3_good_post( const float yout[], const short inner_frame )
{
    double md = 0.0;
    int i, eq;
    if( !hg_pending )
    {
        return;
    }
    hg_pending = 0;
    eq = ( memcmp( hg_o.y2, yout, (size_t) inner_frame * sizeof( float ) ) == 0 );
    for( i = 0; i < inner_frame; i++ )
    {
        double d = fabs( (double) hg_o.y2[i] - (double) yout[i] );
        if( d > md )
        {
            md = d;
        }
    }
    fprintf( h3_tlog, "T2,%ld,%d,%d,%d,%.9g,%d,%s\n", frame, hg_o.clas, hg_bits, eq, md, hg_o.ptr_end, h3_reason_name[hg_o.reason] );
}

/* T1 on good long-block frames: edct( wtda_audio ) against the scaled t_audio_q */
void h3_t1_good( const float t_audio_q[], const float wtda_audio[], const short bfi, const short is_transient,
                 const short output_frame, const short inner_frame )
{
    float X[L_FRAME48k];
    double Xd[H3_NFR], ref[H3_NFR];
    int i;
    h3_init();
    if( !h3_t1 || bfi || is_transient || output_frame != H3_NFR || inner_frame != H3_NFR )
    {
        return;
    }
    edct( wtda_audio, X, H3_NFR );
    h3_fwd( wtda_audio, Xd );
    for( i = 0; i < H3_NFR; i++ )
    {
        ref[i] = (double) t_audio_q[i];
    }
    fprintf( h3_tlog, "T1G,%ld,%.9g,%.9g,%.9g\n", frame, h3_relerr( X, t_audio_q, H3_NFR ), sqrt( h3_energy( t_audio_q, 0, H3_NFR - 1 ) ),
             h3_relerr_d( Xd, ref, H3_NFR ) );
}
