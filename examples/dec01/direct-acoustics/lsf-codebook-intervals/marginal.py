"""Acoustic marginals of public lattice subvectors conditional on directly received bits."""
import numpy as np
from estimate import layout_ids, lattice_statistics, quotient_bounds


def bit_pattern(words, mask, width):
    """Express the projected evidence as a known-value contribution and a place mask."""
    value = np.zeros(len(words), np.int64)
    places = np.zeros(len(words), np.int64)
    for limb in range(0, width, 15):
        n = min(15, width-limb)
        for k in range(n):
            byte, bit = divmod(43-width+limb+k, 8)
            shift = limb+n-1-k
            places |= mask[:,byte].astype(np.int64) << shift
            v = (words[:,byte] >> (7-bit)) & 1
            value |= (v*mask[:,byte]).astype(np.int64) << shift
    return value, places


class BoundaryRanks:
    """Count matching integers below the public q*d boundaries without materializing those integers."""
    def __init__(self, count, divisor, width, mask):
        self.divisor = divisor
        self.width = width
        self.mask = mask
        self.boundary = np.arange(count+1,dtype=np.int64)*divisor
        within = np.minimum(self.boundary,2**width-1)
        self.bits = within & mask
        self.compact = np.zeros_like(within)
        free = 0
        self.free_below = [0]
        for k in range(width):
            if not (mask & (1 << k)):
                self.compact |= ((within >> k) & 1) << free
                free += 1
            self.free_below.append(free)
        self.free_below = np.array(self.free_below,dtype=np.int64)
        self.total = 1 << free

    def counts(self, first, last, base):
        # Free bits above the most significant fixed-bit mismatch contribute
        # the same lower branches as the boundary. At that mismatch exactly
        # one of the two branches contains all admissible lower-bit strings.
        sl = slice(first, last+2)
        xor = self.bits[sl] ^ base
        high_bit = np.frexp(xor)[1]-1
        level = np.maximum(high_bit,0)
        block = np.left_shift(np.int64(1),self.free_below[level])
        rank = (self.compact[sl]//block)*block + (((self.bits[sl] >> level)&1)*block)
        rank = np.where(xor==0,self.compact[sl],rank)
        rank[self.boundary[sl] >= 2**self.width] = self.total
        return np.diff(rank)


def circular_statistics(book, width, mask):
    """Fold the public r rows under positive residues of each unavailable bit."""
    lo, mean, hi = book.copy(),book.astype(np.float64),book.copy()
    for k in range(width):
        if not mask & (1 << k):
            shift = -(1 << k) % len(book)
            lo = np.minimum(lo, np.roll(lo,shift,axis=0))
            mean = .5*(mean+np.roll(mean,shift,axis=0))
            hi = np.maximum(hi,np.roll(hi,shift,axis=0))
    return np.stack([lo,mean,hi],axis=1)


def acoustic_marginals(words, mask, books):
    layout = layout_ids(words, mask)
    original = np.full((len(words),3,16), np.nan)
    exact = np.full_like(original,np.nan)
    refined = np.zeros(len(words),bool)
    for i,book in enumerate(books):
        at = np.flatnonzero(layout==i)
        if not len(at):
            continue
        w,m = words[at],mask[at]
        base,place = bit_pattern(w,m,book.width)
        d = len(book.second)
        low,high = quotient_bounds(w,m,43-book.width,book.width,d)
        original[at,:,:8] = lattice_statistics(book.first,low,high)
        original[at,:,8:] = [book.second.min(axis=0),book.second.mean(axis=0,dtype=float),book.second.max(axis=0)]
        exact[at] = original[at]
        valid = high < len(book.first)
        for observed in np.unique(place[valid]):
            idx = np.flatnonzero(valid & (place==observed))
            ranks = BoundaryRanks(len(book.first),d,book.width,int(observed))
            second = circular_statistics(book.second,book.width,int(observed))
            exact[at[idx],:,8:] = second[base[idx]%d]
            for j in idx:
                l,h = low[j],high[j]
                counts = ranks.counts(l,h,base[j])
                if (counts < 0).any() or counts.sum()!=ranks.total:
                    raise ValueError('quotient marginal probability differs from one')
                sub = book.first[l:h+1]
                available = sub[counts>0]
                exact[at[j],:,:8] = [available.min(axis=0), counts@sub/ranks.total,available.max(axis=0)]
            refined[at[idx]] = True
    return refined, original, exact
