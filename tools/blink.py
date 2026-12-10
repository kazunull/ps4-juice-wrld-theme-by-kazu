"""
Subtle eye blink, painted strictly INSIDE the boy's eye outline.

Nothing is warped or moved: on blink frames a skin-coloured eyelid with a thin
black lid line is drawn over the eye's interior (white + pupil). The eye's own
black outline, the face, hair and girl are never touched; on every other frame
the eye is the original artwork pixel-for-pixel.
"""
import cv2
import numpy as np

import config as C


class Blink:
    def __init__(self, base, face_skin_seed=(700, 610)):
        hsv = cv2.cvtColor(base, cv2.COLOR_BGR2HSV)
        white = ((hsv[..., 2] > 200) & (hsv[..., 1] < 40)).astype(np.uint8)
        n, lab = cv2.connectedComponents(white)
        ex, ey = C.EYE_SEEDS[0]
        eye_white = (lab == lab[ey, ex]).astype(np.uint8)
        # eye region = everything enclosed by the eye's black outline:
        # the connected non-skin blob (white + pupil + outline) around the eye,
        # restricted to a box around the white, holes filled, then eroded by the
        # outline thickness so the outline itself is never painted.
        ys0, xs0 = np.where(eye_white)
        pad = 12
        bx0, bx1 = xs0.min() - pad, xs0.max() + pad
        by0, by1 = ys0.min() - 2 * pad, ys0.max() + pad
        h_, s_, v_ = (hsv[..., i].astype(int) for i in range(3))
        skin = (h_ <= 12) & (s_ > 80) & (v_ > 90)
        nonskin = (~skin).astype(np.uint8)
        box = np.zeros_like(nonskin)
        box[by0:by1, bx0:bx1] = 1
        nonskin &= box
        n2, lab2 = cv2.connectedComponents(nonskin, connectivity=4)
        blob = (lab2 == lab2[ey, ex]).astype(np.uint8)
        cnts, _ = cv2.findContours(blob, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        filled = np.zeros_like(blob)
        cv2.drawContours(filled, cnts, -1, 1, -1)
        k = 2 * int(round(C.BLINK_INSET_PX)) + 1
        interior = cv2.erode(filled, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        # keep only the part connected to the eye white (drops stray hair bits)
        n3, lab3 = cv2.connectedComponents(interior)
        interior = (lab3 == lab3[ey, ex])
        # plus light anti-aliased eye-white pixels hugging the outline (never
        # the dark outline itself), so no white sliver survives a closed lid
        light = (v_ > 120) & (s_ < 80)
        interior |= filled.astype(bool) & light
        self.interior = interior
        cx = float(xs0.mean())
        ys, xs = np.where(self.interior)
        self.top, self.bot = ys.min(), ys.max()
        self.cx = cx
        self.halfw = (xs.max() - xs.min()) / 2.0

        sx, sy = face_skin_seed
        patch = base[sy - 4:sy + 5, sx - 4:sx + 5].reshape(-1, 3).astype(np.float32)
        self.skin = np.median(patch, axis=0)
        self.skin_shadow = self.skin * 0.82              # soft crease shading on the lid
        self.ink = np.array([12.0, 10.0, 10.0])          # comic outline black
        H, W = base.shape[:2]
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def closure(self, t):
        return float(C.BLINK_CLOSURE.get(t, 0.0))

    def apply(self, frame, base_f, t):
        c = self.closure(t)
        if c <= 0:
            return frame
        m = self.interior
        x = self.xx[m]
        y = self.yy[m]
        height = self.bot - self.top
        # lid edge: curved (lowest in the middle), descends with closure
        nx = np.clip((x - self.cx) / self.halfw, -1, 1)
        sag = C.BLINK_LID_SAG_PX * (1 - nx * nx)
        edge = self.top + c * (C.BLINK_CLOSED_LEVEL * height) + sag * c
        d = y - edge                                           # <0 = under the lid
        lid = np.clip(0.5 - d, 0, 1)                            # 1px anti-aliased edge
        line = np.clip(C.BLINK_LINE_PX / 2 + 0.5 - np.abs(d - C.BLINK_LINE_PX / 2), 0, 1)

        src = base_f[m]
        # crease shading: slightly darker right above the lid line
        shade = np.clip(1 + d / 6.0, 0, 1)[:, None]
        lid_col = self.skin * (1 - shade) + self.skin_shadow * shade
        out = src * (1 - lid[:, None]) + lid_col * lid[:, None]
        if c >= 0.999:                                         # fully shut: skin below the line too
            below = np.clip(d + 0.5, 0, 1)[:, None]
            out = out * (1 - below) + self.skin * below
        line_a = (line * min(1.0, c * 2.5))[:, None]
        out = out * (1 - line_a) + self.ink * line_a           # black lid line
        frame[m] = out
        return frame
