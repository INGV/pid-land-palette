from obspy import read, UTCDateTime


class Cutter:

    def __init__(self, config, log):
        self.config = config
        self.log = log

    def cut_mseed_basic(self, file_path, t1, t2):
        t1 = UTCDateTime(t1)
        t2 = UTCDateTime(t2)

        self.log.debug(f"[CUT-basic] file={file_path} start={t1} end={t2}")

        st = read(file_path)

        st.trim(starttime=t1, endtime=t2)

        if len(st) == 0:
            self.log.debug("[CUT-basic] empty result")
            return None

        self.log.debug(
            f"[CUT-basic-result] traces={len(st)} "
            f"npts={[tr.stats.npts for tr in st]}"
        )

        return st

    def cut_mseed_fast(self, file_path, t1, t2):
        t1 = UTCDateTime(t1)
        t2 = UTCDateTime(t2)

        self.log.debug(f"[CUT-fast] file={file_path} start={t1} end={t2}")

        st_head = read(file_path, headonly=True)

        if not st_head:
            return None

        overlap = any(
            not (t2 < tr.stats.starttime or t1 > tr.stats.endtime)
            for tr in st_head
        )

        if not overlap:
            self.log.debug("[CUT-fast] no overlap")
            return None

        st = read(file_path)

        st.trim(starttime=t1, endtime=t2)

        if len(st) == 0:
            self.log.debug("[CUT-fast] empty result after trim")
            return None

        self.log.debug(
            f"[CUT-fast-result] traces={len(st)} "
            f"npts={[tr.stats.npts for tr in st]}"
        )

        return st