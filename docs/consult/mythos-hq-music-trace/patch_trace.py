import sys
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2])
t = src.read_text(errors='replace')
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (a, t.count(a))
    t = t.replace(a, b)
T = 'fprintf(stderr,"HQT,%s,%d,%d\\n",'
rep('    bwe_br = st->core_brate;\n',
    '    bwe_br = st->core_brate;\n    fprintf(stderr,"HQT,entry,%d,%d\\n",(int)st->next_bit_pos,(int)num_bits);\n')
rep('    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n',
    '    fprintf(stderr,"HQT,envstart,%d,%d\\n",(int)st->next_bit_pos,(int)hqswb_clas);\n'
    '    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n'
    '    fprintf(stderr,"HQT,envend,%d,%d\\n",(int)st->next_bit_pos,(int)ebits);\n')
rep('    /* safety check in case of bit errors */\n    if( bit_budget < 2 )',
    '    fprintf(stderr,"HQT,flagsend,%d,%d\\n",(int)st->next_bit_pos,(int)bit_budget);\n'
    '    /* safety check in case of bit errors */\n    if( bit_budget < 2 )')
rep('    tcq_core_LR_dec( st, inp_vector,',
    '    fprintf(stderr,"HQT,tcqstart,%d,%d\\n",(int)st->next_bit_pos,(int)bit_budget);\n    tcq_core_LR_dec( st, inp_vector,')
rep('    /* Prepare floating Rk for next modules */',
    '    fprintf(stderr,"HQT,tcqend,%d,%d\\n",(int)st->next_bit_pos,0);\n    /* Prepare floating Rk for next modules */')
rep('    /*restore the band information */',
    '    fprintf(stderr,"HQT,fgend,%d,%d\\n",(int)st->next_bit_pos,0);\n    /*restore the band information */')
rep('    /* bandwidth switching */',
    '    fprintf(stderr,"HQT,bweend,%d,%d\\n",(int)st->next_bit_pos,0);\n    /* bandwidth switching */')
rep('    deng_cmode = (short) get_next_indice( st, BITS_DE_CMODE );\n',
    '    deng_cmode = (short) get_next_indice( st, BITS_DE_CMODE );\n    fprintf(stderr,"HQT,cmode,%d,%d\\n",(int)st->next_bit_pos,(int)deng_cmode);\n')
# LSB tail start in small_symbol_dec (non-transient)
rep('    /* Decoding LSB bit packing */\n',
    '    fprintf(stderr,"HQT,lsbstart,%d,%d\\n",(int)st->next_bit_pos,(int)bands);\n    /* Decoding LSB bit packing */\n')
out.write_text(t)
