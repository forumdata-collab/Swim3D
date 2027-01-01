#!/usr/bin/env python3
"""Extract 62-bone joint tracks from pose-meta256.json part transforms.

Bones (62): trunk/head 6 (pelvis, spine, chest, neck, head, jaw)
+ per side arm 20 (clavicle, upperarm, upperarm_twist, forearm,
  forearm_twist, hand, thumb x2, index/middle/ring/pinky x3)
+ per side leg 8 (thigh, shin, foot, toe_big x2, toe_second,
  toes_mid, toes_out).  6 + 40 + 16 = 62.
Output: organic/joints62.json (GLB Y-up coords: x swim, y up, z side;
converted from Sculta (x, y_left, z_up) via (x, z, -y)).
Joint positions are derived from part centroids / knuckle spheres;
finger/toe segment endpoints are extrapolated from segment midpoints.
"""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def C(parts, name):
    tr = parts[name]
    c = tr.get("c") or tr.get("mid")
    x, y, z = c
    return np.array([x, z, -y])  # Sculta -> GLB Y-up


def joints_of(parts):
    J = {}
    J["pelvis"] = C(parts, "pelvis")
    J["spine"] = C(parts, "abdomen")
    J["chest"] = C(parts, "chest")
    J["neckbase"] = (C(parts, "chest") + C(parts, "neck")) / 2
    J["head"] = C(parts, "head")
    # head local frame columns (side, up, face) in Sculta coords (gen256 hf)
    u = np.array(parts["head"]["frame"][1])
    u_glb = np.array([u[0], u[2], -u[1]])
    J["headtop"] = J["head"] + u_glb / max(np.linalg.norm(u_glb), 1e-9) * 0.11
    J["jaw"] = C(parts, "jaw")
    J["chin"] = C(parts, "chin")
    for s in ("L", "R"):
        sh = C(parts, f"deltoid_{s}")
        J[f"clav_{s}"] = J["chest"] + (sh - J["chest"]) * 0.30
        J[f"shoulder_{s}"] = sh
        J[f"elbow_{s}"] = C(parts, f"elbow_{s}")
        J[f"ua_mid_{s}"] = (sh + J[f"elbow_{s}"]) / 2
        J[f"wrist_{s}"] = C(parts, f"wrist_{s}")
        J[f"fa_mid_{s}"] = (J[f"elbow_{s}"] + J[f"wrist_{s}"]) / 2
        J[f"palm_{s}"] = C(parts, f"palm_{s}")
        # thumb: base ~ thenar, joint = knuckle, tip extrapolated
        kn = C(parts, f"knuckle_{s}_thumb")
        J[f"thumb_base_{s}"] = C(parts, f"thenar_{s}")
        J[f"thumb_mid_{s}"] = kn
        J[f"thumb_tip_{s}"] = 2 * C(parts, f"finger_{s}_thumb2") - kn
        for f in ("index", "middle", "ring", "pinky"):
            k1 = C(parts, f"knuckle_{s}_{f}1")
            k2 = C(parts, f"knuckle_{s}_{f}2")
            J[f"{f}_base_{s}"] = 2 * C(parts, f"finger_{s}_{f}1") - k1
            J[f"{f}_pip_{s}"] = k1
            J[f"{f}_dip_{s}"] = k2
            J[f"{f}_tip_{s}"] = 2 * C(parts, f"finger_{s}_{f}3") - k2
        J[f"knee_{s}"] = C(parts, f"knee_{s}")
        # hip joint: extrapolate from thigh capsule axis, thigh length 0.42 m
        _dir = J[f"knee_{s}"] - C(parts, f"thigh_{s}")
        J[f"hip_{s}"] = J[f"knee_{s}"] - _dir / max(np.linalg.norm(_dir), 1e-9) * 0.42
        J[f"ankle_{s}"] = C(parts, f"ankle_{s}")
        J[f"foot_{s}"] = C(parts, f"foot_{s}")
        for toe, tag in (("big", "big"), ("second", "second")):
            m1 = C(parts, f"toe_{s}_{toe}1")
            m2 = C(parts, f"toe_{s}_{toe}2")
            mid = (m1 + m2) / 2
            J[f"toe_{tag}_base_{s}"] = 2 * m1 - mid
            J[f"toe_{tag}_mid_{s}"] = mid
            J[f"toe_{tag}_tip_{s}"] = 2 * m2 - mid
        for tag, toes in (("mid", ("third", "fourth")), ("out", ("little",))):
            bases, tips = [], []
            for toe in toes:
                m1 = C(parts, f"toe_{s}_{toe}1")
                m2 = C(parts, f"toe_{s}_{toe}2")
                mid = (m1 + m2) / 2
                bases.append(2 * m1 - mid)
                tips.append(2 * m2 - mid)
            J[f"toes_{tag}_base_{s}"] = np.mean(bases, axis=0)
            J[f"toes_{tag}_tip_{s}"] = np.mean(tips, axis=0)
        # fixfoot (2027-01-01): source toe row is mirrored in foot-local
        # space (gen256 dorsal sign: big toe generated LATERAL, little toe
        # medial, all strokes/phases). Reflect every toe joint across the
        # foot sagittal plane (through toe-base centre, normal = toe-row
        # axis) so big toe is medial; lengths/curl preserved, splay mirrored.
        _bases = [J[f"{t}_base_{s}"] for t in
                  ("toe_big", "toe_second", "toes_mid", "toes_out")]
        _c = np.mean(_bases, axis=0)
        _n = _bases[3] - _bases[0]
        _n = _n / max(np.linalg.norm(_n), 1e-9)
        for _k in list(J):
            if _k.startswith(("toe_", "toes_")) and _k.endswith(f"_{s}"):
                J[_k] = J[_k] - 2.0 * float((J[_k] - _c) @ _n) * _n
        J[f"toe_center_{s}"] = _c
    return J


def bone_list():
    B = [  # (name, parent, head_joint, tail_joint)
        ("pelvis", None, "pelvis", "spine"),
        ("spine", "pelvis", "spine", "chest"),
        ("chest", "spine", "chest", "neckbase"),
        ("neck", "chest", "neckbase", "head"),
        ("head", "neck", "head", "headtop"),
        ("jaw", "head", "jaw", "chin"),
    ]
    for s in ("L", "R"):
        B += [
            (f"clavicle_{s}", "chest", f"clav_{s}", f"shoulder_{s}"),
            (f"upperarm_{s}", f"clavicle_{s}", f"shoulder_{s}", f"elbow_{s}"),
            (f"upperarm_twist_{s}", f"upperarm_{s}", f"ua_mid_{s}", f"elbow_{s}"),
            (f"forearm_{s}", f"upperarm_{s}", f"elbow_{s}", f"wrist_{s}"),
            (f"forearm_twist_{s}", f"forearm_{s}", f"fa_mid_{s}", f"wrist_{s}"),
            (f"hand_{s}", f"forearm_{s}", f"wrist_{s}", f"middle_base_{s}"),
            (f"thumb1_{s}", f"hand_{s}", f"thumb_base_{s}", f"thumb_mid_{s}"),
            (f"thumb2_{s}", f"thumb1_{s}", f"thumb_mid_{s}", f"thumb_tip_{s}"),
        ]
        for f in ("index", "middle", "ring", "pinky"):
            B += [
                (f"{f}1_{s}", f"hand_{s}", f"{f}_base_{s}", f"{f}_pip_{s}"),
                (f"{f}2_{s}", f"{f}1_{s}", f"{f}_pip_{s}", f"{f}_dip_{s}"),
                (f"{f}3_{s}", f"{f}2_{s}", f"{f}_dip_{s}", f"{f}_tip_{s}"),
            ]
        B += [
            (f"thigh_{s}", "pelvis", f"hip_{s}", f"knee_{s}"),
            (f"shin_{s}", f"thigh_{s}", f"knee_{s}", f"ankle_{s}"),
            (f"foot_{s}", f"shin_{s}", f"ankle_{s}", f"toe_center_{s}"),
            (f"toe_big1_{s}", f"foot_{s}", f"toe_big_base_{s}", f"toe_big_mid_{s}"),
            (f"toe_big2_{s}", f"toe_big1_{s}", f"toe_big_mid_{s}", f"toe_big_tip_{s}"),
            (f"toe_second_{s}", f"foot_{s}", f"toe_second_base_{s}", f"toe_second_tip_{s}"),
            (f"toes_mid_{s}", f"foot_{s}", f"toes_mid_base_{s}", f"toes_mid_tip_{s}"),
            (f"toes_out_{s}", f"foot_{s}", f"toes_out_base_{s}", f"toes_out_tip_{s}"),
        ]
    return B


# --- YouTube/Gemini technique audit helpers (2027-01-01, scripts/yt-audit/) ---
def _cdiff(f, f0):
    return (f - f0 + 128.0) % 256.0 - 128.0

def _smooth5(t):
    t = np.clip(t, 0.0, 1.0)
    return t**3 * (10.0 - 15.0 * t + 6.0 * t**2)

def _bell(f, f0, half_w):
    d = _cdiff(f, f0)
    return np.where(np.abs(d) < half_w, np.cos(0.5 * np.pi * d / half_w) ** 4, 0.0)

def _plateau(f, fa, fb, r_in, r_out):
    L = (fb - fa) % 256.0
    d = (f - fa) % 256.0
    w = np.zeros_like(f, dtype=float)
    w[d <= L] = 1.0
    ro = (d > L) & (d < L + r_out)
    w[ro] = _smooth5(1.0 - (d[ro] - L) / r_out)
    ri = d > (256.0 - r_in)
    w[ri] = _smooth5(1.0 - (256.0 - d[ri]) / r_in)
    return w

def _softplus(x, beta):
    z = x / beta
    return beta * (np.maximum(z, 0.0) + np.log1p(np.exp(-np.abs(z))))

def _norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

def _angle(a, b, c):
    v1, v2 = _norm(a - b), _norm(c - b)
    return np.degrees(np.arccos(np.clip(np.einsum("ni,ni->n", v1, v2), -1, 1)))

def _solve_apex(R, M_ref, E_tgt, L1, L2, th_min, th_max):
    """Mid joint M + end E with exact segment lengths L1/L2, apex
    direction from M_ref (own frame, no mirror)."""
    def chord(deg):
        return np.sqrt(L1**2 + L2**2 - 2 * L1 * L2 * np.cos(np.radians(deg)))
    v = E_tgt - R
    d = np.clip(np.linalg.norm(v, axis=1), chord(th_min), chord(th_max))
    u = _norm(v)
    E = R + d[:, None] * u
    p = M_ref - R
    a = p - np.einsum("ni,ni->n", p, u)[:, None] * u
    a = _norm(a)
    s_ = (L1**2 + d**2 - L2**2) / (2 * d)
    h = np.sqrt(np.maximum(L1**2 - s_**2, 0.0))
    M = R + s_[:, None] * u + h[:, None] * a
    return M, E

def _swing(vec, f0, f1):
    k = np.cross(f0, f1)
    c = np.einsum("ni,ni->n", f0, f1)[:, None]
    kv = np.cross(k, vec)
    return vec + kv + np.cross(k, kv) / np.maximum(1.0 + c, 1e-6)

def _sample(track, tau):
    tau = np.mod(tau, 256.0)
    i1 = np.floor(tau).astype(int) % 256
    t = (tau - np.floor(tau))[:, None]
    p0, p1, p2, p3 = track[(i1-1) % 256], track[i1], track[(i1+1) % 256], track[(i1+2) % 256]
    t2, t3 = t*t, t*t*t
    return 0.5 * (2*p1 + (-p0+p2)*t + (2*p0-5*p1+4*p2-p3)*t2 + (-p0+3*p1-3*p2+p3)*t3)

def _warp(dst_knots, src_knots):
    """Monotone periodic PCHIP warp tau(f) (agy yt-audit)."""
    F = np.arange(256.0)
    xk = np.concatenate([dst_knots[:-1]-256, dst_knots, dst_knots[1:]+256]).astype(float)
    yk = np.concatenate([src_knots[:-1]-256, src_knots, src_knots[1:]+256]).astype(float)
    h = np.diff(xk); delta = np.diff(yk)/h
    m = np.zeros_like(xk)
    w1, w2 = 2*h[1:]+h[:-1], h[1:]+2*h[:-1]
    m[1:-1] = (w1+w2)/(w1/delta[:-1] + w2/delta[1:])
    m[0], m[-1] = delta[0], delta[-1]
    idx = np.clip(np.searchsorted(xk, F, side="right")-1, 0, len(xk)-2)
    hi = h[idx]; t = (F-xk[idx])/hi
    return ((2*t**3-3*t**2+1)*yk[idx] + (t**3-2*t**2+t)*hi*m[idx]
            + (-2*t**3+3*t**2)*yk[idx+1] + (t**3-t**2)*hi*m[idx+1]) % 256.0



# --- Wrist-rotation audit (2027-01-01, scripts/wrist-audit/, agy
# Neon-high spec agy-wrist-raw.md). Measured before: back catch wrist
# flex 122-124deg (hand folded back), mid-pull twist spike 31-34deg/f,
# net twist -541/+540deg (spurious -360 winding, push palm skyward
# palm.y +0.99, exit thumb lead only +3.5cm, recovery turn wrong-way
# finishing before apex); free catch flex 82-84 + underwater 31deg/f
# flip at push; breast ulnar break 75-77 + 22deg/f spike; fly exit
# flex 96-100 + 20deg/f spike. Fix: hand cluster rigidly rotated
# about wrist to a target frame = parallel-transported palm baseline
# along forearm dir x twist curve phi(f) + soft-capped/smoothed flex
# (palmar/lateral decomposition). Back phi is the agy spec curve:
# zero-twist underwater (PT alone gives palm outward at entry ->
# palm to feet at mid-pull -> palm inward thumb-first at exit),
# push press bell rel124, catch cup rel52, monotonic 179deg apex
# turnover rel176-224 (peak 7.0deg/f, palm to feet at apex rel200,
# pinky-first set 32f before entry). Other strokes: measured twist
# unwrapped vs PT frame, holonomy ramp removed, slope-limited +
# Gaussian smoothed (sigma free6/fly5.5/breast4), free entry
# thumb-lead tilt bell. Wrist/elbow/shoulder paths untouched.
_WRIST_CAPS = {  # (rel_start, rel_end, cap_tot, cap_palmar, cap_lat)
 "back":   [(0, 20, 20, 18, 12), (20, 148, 28, 26, 14), (148, 256, 20, 18, 12)],
 "free":   [(0, 36, 22, 20, 14), (36, 136, 30, 28, 16),
            (136, 181, 24, 22, 14), (181, 256, 35, 32, 16)],
 "fly":    [(0, 60, 18, 16, 14), (60, 183, 34, 30, 22),
            (183, 250, 30, 26, 18), (250, 256, 18, 16, 14)],
 "breast": [(0, 15, 18, 15, 14), (15, 85, 32, 28, 24),
            (85, 160, 34, 30, 22), (160, 256, 18, 15, 14)],
}
_WRIST_SIGMA = {"free": 6.0, "fly": 5.5, "breast": 4.0}
_WRIST_RMAX = {"free": 6.0, "fly": 6.0, "breast": 5.5}

def _gsmooth256(a, sigma):
    k = np.fft.rfftfreq(256) * 256
    filt = np.exp(-0.5 * (2 * np.pi * k * sigma / 256) ** 2)
    if a.ndim == 1:
        return np.fft.irfft(np.fft.rfft(a) * filt, n=256)
    return np.fft.irfft(np.fft.rfft(a, axis=0) * filt[:, None], n=256, axis=0)

def _rot_ax256(vec, ax, rad):
    ca, sa = np.cos(rad)[:, None], np.sin(rad)[:, None]
    return (vec * ca + np.cross(ax, vec) * sa
            + ax * np.einsum("ni,ni->n", ax, vec)[:, None] * (1 - ca))

def _soft_cap(a, cap):
    """Identity below 0.7cap, asymptote cap above (C1 soft knee)."""
    x = np.abs(a); knee = 0.7 * cap; w = 0.3 * cap
    return np.sign(a) * np.where(x <= knee, x,
                                 knee + w * np.tanh((x - knee) / w))

def _slope_limit(psi, rmax):
    """Conservative diffusion: clamp per-frame steps to rmax deg,
    spreading excess to neighbours (integral/plateaus preserved)."""
    psi = psi.copy()
    for _ in range(2000):
        d = np.roll(psi, -1) - psi
        ex = d - np.clip(d, -rmax, rmax)
        if np.abs(ex).max() < 1e-7:
            break
        adj = 0.5 * ex
        psi += adj - np.roll(adj, 1)
    return psi

def wrist_fix(stroke, J):
    for s in ("L", "R"):
        wr, el, sh = J[f"wrist_{s}"], J[f"elbow_{s}"], J[f"shoulder_{s}"]
        fd = _norm(wr - el)
        hd = _norm(J[f"middle_base_{s}"] - wr)
        pn = _norm(np.cross(J[f"index_base_{s}"] - J[f"pinky_base_{s}"],
                            J[f"middle_tip_{s}"] - wr))
        palm = pn * (-1.0 if s == "L" else 1.0)  # true palm normal
        sgn = 1.0 if s == "L" else -1.0
        f_entry = 0
        if stroke != "breast":
            for f in range(256):
                if (wr[f, 1] > 0 >= wr[(f + 1) % 256, 1]
                        and wr[f, 0] > sh[f, 0]):
                    f_entry = f
        rel = (np.arange(256) - f_entry) % 256
        # parallel-transport palm baseline along fd from entry frame;
        # back seed = outward, prone seed = measured entry palm
        seed = np.array([0.0, 0.0, sgn]) if stroke == "back" else palm[f_entry]
        u = np.zeros((256, 3))
        u0 = seed - (seed @ fd[f_entry]) * fd[f_entry]
        u[f_entry] = u0 / np.linalg.norm(u0)
        for i in range(1, 257):
            f, g = (f_entry + i - 1) % 256, (f_entry + i) % 256
            a, b = fd[f], fd[g]
            k = np.cross(a, b); c = a @ b
            v = (u[f] + np.cross(k, u[f])
                 + np.cross(k, np.cross(k, u[f])) / max(1 + c, 1e-6))
            v = v - (v @ b) * b
            v = v / np.linalg.norm(v)
            if i < 256:
                u[g] = v
            else:
                u256 = v
        pp = _norm(palm - np.einsum("ni,ni->n", palm, fd)[:, None] * fd)
        if stroke == "back":
            hol = np.degrees(np.arctan2(
                np.cross(u[f_entry], u256) @ fd[f_entry], u[f_entry] @ u256))
            r = rel.astype(float)
            def S(x):
                x = np.clip(x, 0, 1)
                return x**3 * (10 - 15 * x + 6 * x**2)
            phi = (sgn * abs(hol) * S((r - 176) / 48.0)
                   + sgn * 25.0 * np.where(np.abs(r - 124) <= 18,
                         np.cos(np.pi * (r - 124) / 36.0) ** 2, 0.0)
                   + sgn * 10.0 * np.where(np.abs(r - 52) <= 28,
                         np.cos(np.pi * (r - 52) / 56.0) ** 2, 0.0))
        else:
            theta = np.degrees(np.arctan2(
                np.einsum("ni,ni->n", np.cross(u, pp), fd),
                np.einsum("ni,ni->n", u, pp)))
            th_rel = theta[(f_entry + np.arange(256)) % 256]
            th_un = np.unwrap(np.radians(th_rel)) * 180 / np.pi
            th256 = np.degrees(np.arctan2(
                np.cross(u256, pp[f_entry]) @ fd[f_entry],
                u256 @ pp[f_entry]))
            net = (th_un[-1] - th_un[0]
                   + ((th256 - th_rel[-1] + 180) % 360 - 180))
            psi = th_un - net * np.arange(256) / 256.0
            psi = _gsmooth256(_slope_limit(psi, _WRIST_RMAX[stroke]),
                              _WRIST_SIGMA[stroke])
            phi = np.zeros(256)
            phi[(f_entry + np.arange(256)) % 256] = (
                psi + net * np.arange(256) / 256.0)
            if stroke == "free":  # entry thumb/index lead tilt
                d = np.abs((rel + 128) % 256 - 128).astype(float)
                phi = phi + sgn * 12.0 * np.where(
                    d <= 36, np.cos(np.pi * d / 72.0) ** 2, 0.0)
        palm_tgt = _rot_ax256(u, fd, np.radians(phi))
        # flex decomposition vs current palm/lateral, soft-cap + smooth
        lat_cur = _norm(np.cross(pp, fd)) * sgn
        lat = _norm(np.cross(palm_tgt, fd)) * sgn
        ap = np.degrees(np.arctan2(np.einsum("ni,ni->n", hd, pp),
                                   np.einsum("ni,ni->n", hd, fd)))
        au = np.degrees(np.arctan2(np.einsum("ni,ni->n", hd, lat_cur),
                                   np.einsum("ni,ni->n", hd, fd)))
        caps = np.zeros((256, 3))
        for a, b, ct, cp, cl in _WRIST_CAPS[stroke]:
            caps[(rel >= a) & (rel < b)] = (ct, cp, cl)
        caps = _gsmooth256(caps, 6.0)
        ap2 = _gsmooth256(_soft_cap(ap, caps[:, 1]), 4.0)
        au2 = _gsmooth256(_soft_cap(au, caps[:, 2]), 4.0)
        tot = np.hypot(ap2, au2)
        scale = np.where(tot > 1e-9,
                         _soft_cap(tot, caps[:, 0]) / np.maximum(tot, 1e-9),
                         1.0)
        ap2, au2 = ap2 * scale, au2 * scale
        hd_tgt = _norm(fd + np.tan(np.radians(ap2))[:, None] * palm_tgt
                       + np.tan(np.radians(au2))[:, None] * lat)
        # rigid rotation current hand frame -> target frame about wrist
        a1 = hd
        a2 = _norm(palm - np.einsum("ni,ni->n", palm, a1)[:, None] * a1)
        b1 = hd_tgt
        b2 = _norm(palm_tgt
                   - np.einsum("ni,ni->n", palm_tgt, b1)[:, None] * b1)
        A = np.stack([a1, a2, np.cross(a1, a2)], axis=2)
        B = np.stack([b1, b2, np.cross(b1, b2)], axis=2)
        R = B @ np.transpose(A, (0, 2, 1))
        hand_js = [j for j in list(J) if j.endswith(f"_{s}") and any(
            k in j for k in ("palm", "thumb", "index", "middle",
                             "ring", "pinky"))]
        for j in hand_js:
            J[j] = wr + np.einsum("nij,nj->ni", R, J[j] - wr)
            # breast: no midline clamp here -- the old softplus wall
            # (lim 1cm) compressed fingertips -37% and caused the
            # crossed-hands look; breast_arm_fix below rebuilds the
            # arm with guaranteed own-side clearance instead.
    return J

# --- Breaststroke foot-rotation audit (2027-01-01, scripts/
# breast-foot-audit/, agy Neon-high spec agy-foot-raw.md). User:
# especially foot rotation -- evert/dorsiflex timing+angle+smoothness,
# sole facing back to push, squeeze turning back together.
# Measured before (TRUE sole: prone glide sole UP, dorsal down;
# sole=-sgn*norm(cross(toe_row,fd))): sole_back -0.37..-0.09 at catch
# (sole faced forward-up-out, no push surface; old code only 14deg
# rotation about shin), yaw_out L110/R129deg (toes forward-out, big
# toe flipped lateral -5..-6cm, toe sep 1.08-1.22m), toes out early
# (81deg @f152 recovery), interior 115 plateau then late dorsiflex,
# plantarflex snap dinterior 14.1deg/f, twist_shin spike 24-28deg/f,
# L/R foot asymmetry 10-13cm, toe y max -2.5cm.
# Fix (agy spec): rigid foot/toe cluster in exact target frame
# [fd, sole, u_lat] from 3 PCHIP+Gaussian(sigma2) scalar curves --
# yaw_out, interior_tc (pitch solved exact vs shin), subtalar roll e
# (medial/big-toe edge deeper, sole back-and-out at catch flipping
# back-and-in at squeeze). Local offsets from glide f240 L, R exact
# mirror, blend window f126-218 (glide bit-identical). Hip/knee/
# ankle paths untouched. Blender retarget foot/toe refs changed
# kn -> signed toe row (was flipping R mesh foot 130-161deg).
_FOOT_KNOT_F = [0, 120, 128, 136, 144, 152, 160, 168, 176, 182, 188,
                194, 200, 206, 212, 220, 256]
_FOOT_YAW = [0, 0, 0, 1, 4, 12, 26, 50, 70, 76, 72, 58, 34, 12, 2, 0, 0]
_FOOT_INT = [168, 168, 168, 160, 144, 128, 110, 93, 83, 80, 81, 86,
             110, 146, 164, 168, 168]
_FOOT_E = [0, 0, 0, 0, 0, -4, -12, -23, -30, -32, -31, -27, -18, -7,
           0, 0, 0]

def _pchip256(kx, ky):
    """Periodic Fritsch-Carlson monotone cubic, sampled 0..255."""
    kx = np.array(kx, float); ky = np.array(ky, float)
    h = np.diff(kx); delta = np.diff(ky) / h
    m = np.zeros_like(ky)
    for i in range(1, len(ky) - 1):
        if delta[i - 1] * delta[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / delta[i - 1] + w2 / delta[i])
    m[0] = m[-1] = 0.0
    F = np.arange(256.0)
    idx = np.clip(np.searchsorted(kx, F, side="right") - 1, 0, len(kx) - 2)
    hi = h[idx]; t = (F - kx[idx]) / hi
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * ky[idx]
            + (t3 - 2 * t2 + t) * hi * m[idx]
            + (-2 * t3 + 3 * t2) * ky[idx + 1]
            + (t3 - t2) * hi * m[idx + 1])

def breast_foot_fix(J):
    F = np.arange(256.0)
    yaw = np.radians(_gsmooth256(_pchip256(_FOOT_KNOT_F, _FOOT_YAW), 2.0))
    alpha = np.radians(_gsmooth256(_pchip256(_FOOT_KNOT_F, _FOOT_INT), 2.0))
    e = np.radians(_gsmooth256(_pchip256(_FOOT_KNOT_F, _FOOT_E), 2.0))
    s, sgn = "L", -1.0
    ank, knee = J[f"ankle_{s}"], J[f"knee_{s}"]
    shin = _norm(ank - knee)
    a = -shin
    # exact pitch: fd.a = cos(alpha), fd=(-cos th cos yaw, sin th,
    # sgn cos th sin yaw); lower branch, toes submerged
    A = -a[:, 0] * np.cos(yaw) + sgn * a[:, 2] * np.sin(yaw)
    B = a[:, 1]
    R = np.hypot(A, B)
    base = np.arctan2(B, A)
    off = np.arccos(np.clip(np.cos(alpha) / np.maximum(R, 1e-9), -1, 1))
    cands = []
    for cand in (base + off, base - off):
        cands.append((cand + np.pi) % (2 * np.pi) - np.pi)
    theta = np.where((cands[0] >= -np.pi / 2) & (cands[0] <= np.pi / 2)
                     & ((cands[1] < -np.pi / 2) | (cands[1] > np.pi / 2)
                        | (cands[0] < cands[1])), cands[0], cands[1])
    fd = np.column_stack([-np.cos(theta) * np.cos(yaw), np.sin(theta),
                          sgn * np.cos(theta) * np.sin(yaw)])
    n0 = _norm(shin - np.einsum("ni,ni->n", shin, fd)[:, None] * fd)
    u0 = _norm(-sgn * np.cross(fd, n0))
    sole = np.cos(e)[:, None] * n0 + np.sin(e)[:, None] * u0
    ulat = -np.sin(e)[:, None] * n0 + np.cos(e)[:, None] * u0
    Bm = np.stack([fd, sole, ulat], axis=2)  # columns
    # local offsets from glide f240 (current L frame there)
    g = 240
    fd_g = _norm(J[f"toe_center_{s}"] - ank)[g]
    row_g = _norm(J[f"toes_out_base_{s}"] - J[f"toe_big_base_{s}"])[g]
    sole_g = -sgn * _norm(np.cross(row_g, fd_g)[None])[0]
    ulat_g = -sgn * np.cross(fd_g, sole_g)
    Bg = np.stack([fd_g, sole_g, ulat_g], axis=1)
    W = _smooth5((F - 126) / 14.0) * (1 - _smooth5((F - 208) / 10.0))
    foot_js = [j for j in list(J) if j.endswith("_L") and any(
        k in j for k in ("foot", "toe"))]
    for j in foot_js:
        r_loc = Bg.T @ (J[j][g] - ank[g])
        p_new = ank + np.einsum("nij,j->ni", Bm, r_loc)
        p_blend = (1 - W)[:, None] * J[j] + W[:, None] * p_new
        J[j] = p_blend
        jr = j[:-2] + "_R"
        J[jr] = p_blend * np.array([1.0, 1.0, -1.0])
    return J

# --- Freestyle shoulder-roll audit (2027-01-01, scripts/
# free-shoulder-audit/, agy Neon-high spec agy-shoulder-raw.md).
# Measured before: shoulder roll -42..+44deg (30-45 target OK,
# smooth 1.56deg/f, antisym rms 0.8) but peak 18f BEFORE recovery
# apex and zero crossing just before entry (flat/wide/bent entry:
# elbow 76-79deg, wrist |z| 0.44); hip roll only +-23 (53% of
# shoulders, twist 21deg, hips lag 9f at zero); head rolled fully
# with trunk. Shifting peak earlier submerges recovery arm (tested).
# Fix (agy spec): shoulder roll curve shifted LATER +10f, amplitude
# x0.98 (-> +-42deg), exact antisymmetry; hip roll x1.21 shifted
# +3f (-> +-28deg, hips lead shoulders, twist <=15); upper body
# rotated about swim axis through pelvis by delta_u, legs by
# delta_h, head counter-rotated 85% of target roll about neckbase
# (residual head roll ~6deg). Arm paths relative trunk preserved.
def _roll_deg(J, a, b):
    v = J[b] - J[a]
    return np.degrees(np.arctan2(v[:, 1], np.abs(v[:, 2])))

def _sample1(a, tau):
    tau = np.mod(tau, 256.0)
    i = np.floor(tau).astype(int) % 256
    t = tau - np.floor(tau)
    return a[i] * (1 - t) + a[(i + 1) % 256] * t

def _antisym(a):
    return 0.5 * (a - np.roll(a, -128))

def _rot_x_pivot(J, joints, pivot, delta_deg):
    th = np.radians(-delta_deg)  # convention: theta subtracts roll
    c, sn = np.cos(th), np.sin(th)
    for j in joints:
        dy = J[j][:, 1] - pivot[:, 1]
        dz = J[j][:, 2] - pivot[:, 2]
        J[j][:, 1] = pivot[:, 1] + dy * c - dz * sn
        J[j][:, 2] = pivot[:, 2] + dy * sn + dz * c

def free_shoulder_fix(J):
    F = np.arange(256.0)
    sr = _roll_deg(J, "shoulder_L", "shoulder_R")
    hr = _roll_deg(J, "hip_L", "hip_R")
    sr_t = _antisym(0.98 * _sample1(sr, F - 10.0))
    hr_t = _antisym(1.21 * _sample1(hr, F - 3.0))
    delta_u = _gsmooth256(sr_t - sr, 2.0)
    delta_h = _gsmooth256(hr_t - hr, 2.0)
    pelvis = J["pelvis"].copy()
    upper = [j for j in J if j != "pelvis" and not any(
        k in j for k in ("hip_", "knee", "ankle", "foot", "toe"))]
    legs = [j for j in J if any(
        k in j for k in ("hip_", "knee", "ankle", "foot", "toe"))]
    _rot_x_pivot(J, upper, pelvis, delta_u)
    _rot_x_pivot(J, legs, pelvis, delta_h)
    head = [j for j in ("head", "headtop", "jaw", "chin") if j in J]
    _rot_x_pivot(J, head, J["neckbase"].copy(), -0.85 * sr_t)
    return J

# --- Freestyle roll-breathing (2027-01-01, user: breathing segment
# missing; agy Neon-high audit scripts/free-breath-audit/ + user Gemini
# standard). Measured before: head turn existed (peak 92deg @f47) but
# mouth proxy max -6.7cm, both goggles under (R -2.9/L -9.9cm), turn
# already 33deg @f0 with 3.13deg/f wrap snap; captions described a
# breath the 3D never showed. Gemini timing: core body roll 35-45deg
# (already +-42.3), no head lift; exhale ~75% of cycle small bubbles
# (app particles); start turning head while R pushes + L enters/
# reaches (L entry f225, reach f240, R exit f10), inhale as R exits
# and elbow lifts (mouth clears f33, peak turn 90deg f40-48 with roll
# peak, one goggle under in bow-wave pocket), head back down BEFORE
# recovery arm passes head (turn 0 by f82, wrist passes head x f90,
# R entry f97); front-quadrant arm timing untouched. Unilateral R
# breath every 2 strokes (bilateral every-3 cannot loop in 256f).
# Fix (agy architecture): reshape head turn to keyframe curve (rotate
# head cluster about swim axis through neckbase, pitch unchanged) +
# graduated axial lift bell (spine +1.0/chest +2.8/clav +1.4/
# neckbase +4.9/head +8.3cm, exact link lengths by x reprojection;
# pelvis/shoulders/arms/legs bit-identical) + jaw opening bell.
def free_breath_fix(J):
    F = np.arange(256.0)
    J0 = {j: v.copy() for j, v in J.items()}
    up = _norm(J["headtop"] - J["head"])
    chin_v = J["chin"] - J["head"]
    face = _norm(chin_v - np.einsum("ni,ni->n", chin_v, up)[:, None] * up)
    turn0 = np.degrees(np.arctan2(face[:, 2], -face[:, 1]))
    kx = [0, 10, 22, 30, 40, 48, 56, 62, 74, 82, 216, 228, 240, 256]
    ky = [24, 38, 62, 80, 90, 90, 76, 58, 18, 0, 0, 2, 8, 24]
    tgt = _slope_limit(_gsmooth256(_pchip256(kx, ky), 1.5), 2.8)
    tgt = np.clip(tgt, 0.0, 92.0)
    _rot_x_pivot(J, ["head", "headtop", "jaw", "chin"],
                 J["neckbase"].copy(), tgt - turn0)
    bell = _gsmooth256(_plateau(F, 40, 50, 52, 44), 3.0)
    bell = np.clip(bell / bell.max(), 0.0, 1.0)
    lifts = {"spine": 0.010, "chest": 0.028, "clav_L": 0.014,
             "clav_R": 0.014, "neckbase": 0.049, "head": 0.083,
             "headtop": 0.083, "jaw": 0.083, "chin": 0.083}
    for j, w in lifts.items():
        J[j][:, 1] += w * bell
    downstream = {
        "spine": ["spine", "chest", "neckbase", "head", "headtop",
                  "jaw", "chin", "clav_L", "clav_R"],
        "chest": ["chest", "neckbase", "head", "headtop", "jaw",
                  "chin", "clav_L", "clav_R"],
        "neckbase": ["neckbase", "head", "headtop", "jaw", "chin"],
        "head": ["head", "headtop", "jaw", "chin"]}
    for a, b in (("pelvis", "spine"), ("spine", "chest"),
                 ("chest", "neckbase"), ("neckbase", "head")):
        L = np.linalg.norm(J0[b] - J0[a], axis=1)
        dy = J[b][:, 1] - J[a][:, 1]
        dz = J[b][:, 2] - J[a][:, 2]
        dx_old = J[b][:, 0] - J[a][:, 0]
        dx = np.sign(dx_old) * np.sqrt(np.maximum(L**2 - dy**2 - dz**2, 1e-6))
        shift = (J[a][:, 0] + dx) - J[b][:, 0]
        for j in downstream[b]:
            J[j][:, 0] += shift
    # jaw opening: chin rotates about head side axis (hinge), opening
    # toward -up; inhale bell f26-58 peak f40-48, small parting during
    # finish-exhale f4-32. Jaw/chin lengths preserved exactly.
    up = _norm(J["headtop"] - J["head"])
    chin_v = J["chin"] - J["head"]
    face = _norm(chin_v - np.einsum("ni,ni->n", chin_v, up)[:, None] * up)
    side_r = _norm(np.cross(face, up))
    if np.median(np.einsum("ni,ni->n", side_r,
                           J["shoulder_R"] - J["shoulder_L"])) < 0:
        side_r = -side_r
    jawbell = np.maximum(_plateau(F, 40, 48, 14, 10),
                         0.35 * _plateau(F, 12, 24, 8, 8))
    ang = np.radians(10.0 * jawbell)
    chin_a = J["jaw"] + _rot_ax256(J["chin"] - J["jaw"], side_r, ang)
    sgn = 1.0 if float((chin_a[44] - J["chin"][44]) @ (-up[44])) > 0 else -1.0
    J["chin"] = J["jaw"] + _rot_ax256(J["chin"] - J["jaw"], side_r, sgn * ang)
    return J

# --- Freestyle 2-beat/6-beat kick calibration (2027-01-01, user Gemini
# shares + agy Neon-high spec scripts/kick-audit/agy-kick-raw.md).
# Measured before: 6 troughs but gaps 33/35/50/47/31/60f, diagonal
# entry beats weakest (L downbeat vel -0.16 m/s at R entry f98 vs
# -0.89 off-beat), breath window ankle split dy -0.20/dz 0.208.
# Fix: rebuild knee/ankle/toe from ankle-y + knee-angle PCHIP profiles
# (hip track bit-identical, bone lengths exact 0.42/0.42, exact 128f
# L/R antisymmetry, narrow corridor |ankle z| 0.068-0.078).
# 6-beat: troughs L f109/193/23, R f237/65/151 (beats 1&4 heavy
# diagonal, downbeat vel peak exactly at entries f98/f226, -1.08 m/s;
# light beats -0.64..-0.69). 2-beat (free2 track): only diagonal
# beats L f109/R f237, streamline trail between, breath split ~0.
def _periodic_pchip(knots):
    ks = sorted(knots)
    ext = [(f - 256, v) for f, v in ks] + ks + [(f + 256, v) for f, v in ks]
    kx = np.array([f for f, _ in ext], float)
    ky = np.array([v for _, v in ext], float)
    h = np.diff(kx); delta = np.diff(ky) / h
    m = np.zeros_like(ky)
    for i in range(1, len(ky) - 1):
        if delta[i - 1] * delta[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / delta[i - 1] + w2 / delta[i])
    F = np.arange(256.0)
    idx = np.clip(np.searchsorted(kx, F, side="right") - 1, 0, len(kx) - 2)
    hi = h[idx]; t = (F - kx[idx]) / hi
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * ky[idx]
            + (t3 - 2 * t2 + t) * hi * m[idx]
            + (-2 * t3 + 3 * t2) * ky[idx + 1]
            + (t3 - t2) * hi * m[idx + 1])


def free_kick_fix(J, mode):
    if mode == "free":  # 6-beat L profile (R = +128f mirror)
        yk = [(23, -0.27), (47, -0.10), (70, -0.02), (90, -0.115),
              (108, -0.34), (132, -0.16), (155, -0.04), (175, -0.125),
              (193, -0.27), (217, -0.13), (241, -0.05), (5, -0.135)]
        kk = [(70, 163), (85, 146), (108, 168), (155, 164), (170, 152),
              (193, 167), (241, 164), (0, 152), (23, 167)]
    else:  # free2: 2-beat, diagonal beats only + streamline trail
        yk = [(48, -0.15), (72, -0.03), (90, -0.115), (108, -0.34),
              (132, -0.20), (154, -0.15), (200, -0.145), (236, -0.08),
              (26, -0.15)]
        kk = [(72, 163), (85, 148), (108, 168), (154, 170), (236, 171),
              (48, 170)]
    yL = _gsmooth256(_periodic_pchip(yk), 1.2)
    kapL = _gsmooth256(_periodic_pchip(kk), 1.5)
    L1 = L2 = 0.42
    for side, shift, sgn in (("L", 0, -1.0), ("R", 128, 1.0)):
        y = np.roll(yL, shift)
        kap = np.radians(np.roll(kapL, shift))
        hip = J[f"hip_{side}"]
        z = sgn * (0.068 + 0.010 * np.clip((y + 0.34) / 0.32, 0, 1))
        dist = np.sqrt(L1**2 + L2**2 - 2 * L1 * L2 * np.cos(kap))
        dy = y - hip[:, 1]; dz = z - hip[:, 2]
        dx = -np.sqrt(np.maximum(dist**2 - dy**2 - dz**2, 0.01))
        ank = np.column_stack([hip[:, 0] + dx, y, z])
        u = _norm(ank - hip)
        a = dist / 2.0
        h = np.sqrt(np.maximum(L1**2 - a**2, 0.0))
        pole = np.tile(np.array([0.0, -1.0, 0.0]), (256, 1))
        pole = _norm(pole - np.einsum("ni,ni->n", pole, u)[:, None] * u)
        knee = hip + a[:, None] * u + h[:, None] * pole
        # foot/toe rigid frame: foot pitch = shin pitch + plantarflex
        shin = _norm(ank - knee)
        shin_pitch = np.arctan2(-shin[:, 1], -shin[:, 0])
        fp = np.clip(_gsmooth256(shin_pitch + np.radians(24.0), 2.0),
                     np.radians(-4.0), np.radians(42.0))
        fd = np.column_stack([-np.cos(fp), -np.sin(fp), np.zeros(256)])
        ulat0 = np.tile(np.array([0.0, 0.0, sgn]), (256, 1))
        sole = _norm(-sgn * np.cross(ulat0, fd))
        ulat = _norm(-sgn * np.cross(fd, sole))
        Bm = np.stack([fd, sole, ulat], axis=2)
        g = 240 if side == "L" else 112
        old_ank = J[f"ankle_{side}"]
        fd_g = _norm(J[f"toe_center_{side}"] - old_ank)[g]
        row_g = _norm(J[f"toes_out_base_{side}"]
                      - J[f"toe_big_base_{side}"])[g]
        sole_g = -sgn * _norm(np.cross(row_g, fd_g)[None])[0]
        ulat_g = -sgn * np.cross(fd_g, sole_g)
        Bg = np.stack([fd_g, sole_g, ulat_g], axis=1)
        foot_js = [j for j in list(J) if j.endswith(f"_{side}")
                   and ("toe" in j or "foot" in j)]
        for j in foot_js:
            r_loc = Bg.T @ (J[j][g] - old_ank[g])
            J[j] = ank + np.einsum("nij,j->ni", Bm, r_loc)
        J[f"ankle_{side}"] = ank
        J[f"knee_{side}"] = knee
    return J

# --- Breaststroke arm audit (2027-01-01, user: from display frame 90
# every arm action improved, hands look crossed; agy Neon-high spec
# scripts/breast-arm-audit/agy-breast-arm-raw.md). Measured before:
# no joint crossed midline, but fingertip L-R gap 2.0cm@disp128,
# elbow own-z 0.30 vs wrist 0.06 (forearm transverse across chest),
# wrist_fix midline wall compressed fingertips -37%, elbow below
# wrist at gather, L/R asymmetry to 6.4cm, shoot 44f peak 1.13m/s,
# chin out 38f head pitch 43deg. Fix: mirror-averaged arm base +
# landmark wrist PCHIP (outsweep catch -> high-elbow insweep ->
# gather under chin -> Olympic prayer shoot -> stacked streamline) x
# Prayer2 revision 2027-01-01 (user: screenshot clearly crossed
# arms; screenshot gate): DEF mesh arm sits systematically
# ~10-11cm medial of joint layer in gather/shoot (delta-FK drift,
# measured in Blender: joint wrist own-z 1.4cm -> mesh -10cm
# crossed, joint elbow 19cm -> mesh 9cm), so joint-layer prayer
# rendered as crossed arms. Compensate wrown +~10cm and poleown
# -0.10 so the MESH itself is prayer (mesh wrist own-z ~0,
# mesh elbow gap ~17cm, forearms near-parallel, no X);
# fingertips up-forward in prayer rotating forward in shoot;
# stack delayed, fingers adducted together.
# phased elbow pole + exact 2-bone IK (L1/L2 glide lengths) + rigid
# hand reorient (hd yaw/pitch + palm roll: palm back-in at catch,
# palms facing each other thumbs-up at gather, palm down at lock),
# blend disp80-96 in / 220-248 out (glide/outsweep base symmetric).
# Head: pitch-only rotation about neckbase (peak 26.5deg, chin out
# ~22f, tuck with shoot); trunk/shoulder/legs untouched.
_BREAST_ARM_K = [
 # disp wrx    wry    wrown  polex poley poleown hdyaw hdpitch palmroll
 (68,  .966, -.208, .304, -.05, .45, .89,  -8, -45,  55),
 (84,  .850, -.220, .255,  .00, .65, .76,  55, -55,  20),
 (90,  .810, -.240, .225,  .05, .72, .69,  62, -50,  10),
 (96,  .770, -.260, .190,  .05, .45, .55,  58, -42,   0),
 (104, .730, -.280, .200,  .00, .00, .40,  48, -32,  -5),
 (112, .705, -.270, .170, -.02, -.55, .05, 34, -20, -12),
 (118, .700, -.245, .140, -.05, -.85, -.08, 18,  2,  -8),
 (124, .712, -.205, .120,  .00, -.95, -.10,  6, 28,  -2),
 (128, .730, -.180, .115,  .00, -.95, -.10,  6, 38,   0),
 (132, .782, -.148, .115,  .00, -.95, -.10,  6, 30,   0),
 (136, .862, -.108, .110,  .00, -.93, -.10,  6, 18,   0),
 (140, .940, -.075, .115,  .00, -.90, -.08,  6,  8,   0),
 (144, .990, -.062, .110,  .00, -.85, -.02,  5,  2,   5),
 (148, 1.022, -.062, .100,  .00, -.75, .10,  5,  -2,  20),
 (154, 1.045, -.080, .090,  .00, -.55, .40,  6,  -4,  55),
 (162, 1.060, -.120, .085,  .00, -.30, .75,  6.5, -6,  90),
 (176, 1.069, -.200, .085,  .00, -.15, .98,  6.5, -8,  90),
 (196, 1.067, -.310, .090,  .00, -.15, .98,  6.5, -10, 90),
 (220, 1.063, -.250, .090,  .00, -.15, .98,  6.5, -10, 90),
 (232, 1.064, -.228, .090,  .00, -.15, .98,  6.5, -10, 90),
 (248, 1.070, -.230, .052, .00, -.15, .98,  5, -10,  90),
]

def breast_arm_fix(J):
    F = np.arange(256.0)
    K = _BREAST_ARM_K
    kx = [0] + [k[0] - 1 for k in K] + [255]
    def curve(col, smooth=0.8):
        ky = [K[-1][col]] + [k[col] for k in K] + [K[-1][col]]
        v = _pchip256(kx, ky)
        return _gsmooth256(v, smooth) if smooth else v
    wrx, wry, wrown = curve(1), curve(2), curve(3)
    pole = np.column_stack([curve(4, 3.0), curve(5, 3.0), curve(6, 3.0)])
    hdyaw, hdpitch, palmroll = curve(7, 1.5), curve(8, 1.5), curve(9, 2.0)
    w = _plateau(F, 95, 232, 16, 16)  # in disp80-96, out disp233-248
    # mirror-average original arm base (exact L/R symmetry)
    for j in list(J):
        if j.endswith("_L") and any(k in j for k in
                ("elbow", "ua_mid", "wrist", "fa_mid", "palm", "thumb",
                 "index", "middle", "ring", "pinky")):
            r = j[:-2] + "_R"
            mir = J[r].copy(); mir[:, 2] *= -1
            avg = (J[j] + mir) / 2
            J[j] = avg
            back = avg.copy(); back[:, 2] *= -1
            J[r] = back
    L1, L2 = 0.2742, 0.2749
    for s, sgn in (("L", -1.0), ("R", 1.0)):
        S = J[f"shoulder_{s}"]
        W_tgt = np.column_stack([wrx, wry, sgn * wrown])
        # streamline stack (user 2027-01-01 Olympic prayer shoot):
        # R hand over L, palms down, thumb lock; in disp149-162,
        # hold to disp220, release with blend-out to disp248.
        sw = _plateau(F, 158, 231, 12, 16)  # stack late: prayer held through shoot
        top = 1.0 if s == "R" else -1.0
        W_tgt[:, 1] += top * 0.011 * sw
        W_tgt[:, 0] += (-0.0015 if s == "R" else 0.0015) * sw
        v = W_tgt - S; dist = np.linalg.norm(v, axis=1)
        scale = np.minimum(1.0, (L1 + L2 - 0.002) / np.maximum(dist, 1e-9))
        W_tgt = S + v * scale[:, None]
        u = _norm(W_tgt - S); dd = np.linalg.norm(W_tgt - S, axis=1)
        p_ref = pole.copy(); p_ref[:, 2] *= sgn
        n = _norm(p_ref - np.einsum("ni,ni->n", p_ref, u)[:, None] * u)
        a = (L1**2 - L2**2 + dd**2) / (2 * dd)
        h = np.sqrt(np.maximum(L1**2 - a**2, 0.0))
        E_tgt = S + a[:, None] * u + h[:, None] * n
        E_tgt = _gsmooth256(E_tgt, 1.5)  # apex swing near full extension
        wr0 = J[f"wrist_{s}"]
        hd_cur = _norm(J[f"middle_base_{s}"] - wr0)
        pn_cur = _norm(np.cross(J[f"index_base_{s}"] - J[f"pinky_base_{s}"],
                                J[f"middle_tip_{s}"] - wr0))
        palm_cur = pn_cur * (-1.0 if s == "L" else 1.0)
        yaw, pit = np.radians(hdyaw), np.radians(hdpitch)
        hd_tgt = np.column_stack([np.cos(yaw) * np.cos(pit), np.sin(pit),
                                  -sgn * np.sin(yaw) * np.cos(pit)])
        roll = np.radians(palmroll)
        palm_tgt = np.column_stack([np.zeros(256), -np.sin(roll),
                                    -sgn * np.cos(roll)])
        back = _plateau(F, 83, 117, 12, 14)  # palm faces back at catch
        palm_tgt[:, 0] -= 0.55 * back
        palm_tgt = _norm(palm_tgt)
        a1 = hd_cur
        a2 = _norm(palm_cur - np.einsum("ni,ni->n", palm_cur, a1)[:, None] * a1)
        b1 = hd_tgt
        b2 = _norm(palm_tgt - np.einsum("ni,ni->n", palm_tgt, b1)[:, None] * b1)
        A = np.stack([a1, a2, np.cross(a1, a2)], axis=2)
        B = np.stack([b1, b2, np.cross(b1, b2)], axis=2)
        R = B @ np.transpose(A, (0, 2, 1))
        hand_js = [j for j in list(J) if j.endswith(f"_{s}") and any(
            k in j for k in ("palm", "thumb", "index", "middle",
                             "ring", "pinky"))]
        new = {j: W_tgt + np.einsum("nij,nj->ni", R, J[j] - wr0)
               for j in hand_js}
        for j, tgt in [(f"elbow_{s}", E_tgt),
                       (f"wrist_{s}", W_tgt)] + list(new.items()):
            J[j] = J[j] * (1 - w[:, None]) + tgt * w[:, None]
        J[f"ua_mid_{s}"] = (S + J[f"elbow_{s}"]) / 2
        J[f"fa_mid_{s}"] = (J[f"elbow_{s}"] + J[f"wrist_{s}"]) / 2
    # prayer thumb tuck (revised 2027-01-01, user: look closely at
    # the thumbs): the old x-axis rotation swung the thumb chain
    # OUT of the hand plane to the dorsal-lateral side, so in mesh
    # space the prayer thumbs stuck out like two horns (mesh tip
    # gap 15.2cm @disp128, tip 7.7cm lateral of midline, above the
    # index knuckle). Rebuild the chain in the hand plane instead:
    # proximal segment along the finger direction tilted slightly
    # to the radial (thumb) side, distal segment flexing a touch
    # toward the palm, so the thumb lies flat alongside the index
    # finger in prayer/shoot and points forward over the other
    # hand in the stacked streamline (thumb lock, never erect).
    # Segment lengths preserved; blend disp111-127 in, full
    # disp127-171, out to disp191 (no jumps).
    tw = _plateau(F, 126, 170, 16, 20) * w
    for s, sgn in (("L", -1.0), ("R", 1.0)):
        hd = _norm(J[f"middle_base_{s}"] - J[f"wrist_{s}"])
        pn = _norm(np.cross(J[f"index_base_{s}"] - J[f"pinky_base_{s}"],
                            J[f"middle_tip_{s}"] - J[f"wrist_{s}"]))
        pn = pn * (-1.0 if s == "L" else 1.0)  # palm normal
        # thumb (radial) side in hand plane; sign flips per hand
        # because the palm normal mirrors with the hand
        radial = _norm(sgn * np.cross(hd, pn))
        dir_mid = _norm(hd + 0.30 * radial - 0.05 * pn)
        dir_tip = _norm(hd + 0.05 * radial + 0.08 * pn)
        base = J[f"thumb_base_{s}"]
        len1 = np.linalg.norm(J[f"thumb_mid_{s}"] - base, axis=1)
        len2 = np.linalg.norm(J[f"thumb_tip_{s}"] - J[f"thumb_mid_{s}"],
                              axis=1)
        mid_tgt = base + dir_mid * len1[:, None]
        tip_tgt = mid_tgt + dir_tip * len2[:, None]
        J[f"thumb_mid_{s}"] = (J[f"thumb_mid_{s}"] * (1 - tw[:, None])
                               + mid_tgt * tw[:, None])
        J[f"thumb_tip_{s}"] = (J[f"thumb_tip_{s}"] * (1 - tw[:, None])
                               + tip_tgt * tw[:, None])
    # finger adduction (user 2027-01-01: stacked fingers splayed):
    # pull index/ring/pinky pip/dip/tip toward middle finger in the
    # hand plane (y/z only) during prayer->glide so fingers stay
    # together; bases untouched, catch-phase spread preserved.
    fw = _plateau(F, 122, 231, 12, 16) * w
    for s in ("L", "R"):
        for fing in ("index", "ring", "pinky"):
            for seg in ("pip", "dip", "tip"):
                j, m = f"{fing}_{seg}_{s}", f"middle_{seg}_{s}"
                J[j][:, 1:] += (J[m][:, 1:] - J[j][:, 1:]) * (0.32 * fw)[:, None]
    # head/breathing: pitch-only rotation about neckbase
    neck = J["neckbase"]
    pitch_orig = np.degrees(np.arctan2((J["head"] - neck)[:, 1],
                                       (J["head"] - neck)[:, 0]))
    pkx = [0, 83, 95, 107, 119, 125, 131, 139, 149, 159, 171, 255]
    pky = [pitch_orig[0], pitch_orig[83], 17, 22, 26.5, 26.5, 20, 12, 4,
           -1, pitch_orig[171], pitch_orig[255]]
    pitch_tgt = _gsmooth256(_pchip256(pkx, pky), 2.0)
    hw = _plateau(F, 91, 171, 8, 8)
    dpitch = np.radians((pitch_tgt - pitch_orig) * hw)
    c, sn = np.cos(dpitch), np.sin(dpitch)
    for j in ("head", "headtop", "jaw", "chin"):
        dx = J[j][:, 0] - neck[:, 0]; dy = J[j][:, 1] - neck[:, 1]
        J[j][:, 0] = neck[:, 0] + dx * c - dy * sn
        J[j][:, 1] = neck[:, 1] + dx * sn + dy * c
    return J

# --- Biomechanics calibration (2027-01-01, user Gemini shares + agy
# Neon-high spec scripts/biomech-audit/agy-biomech-raw.md). Measured
# before: EVF forearm tilt best free 32-33/fly 31-34deg (never <25),
# back hip roll +-34 (shoulder +-44 already 40-50 target), breast knee
# sep max 0.42m = shoulder width, fly chest/pelvis H2 zero-lag standing
# wave + ankle troughs f107/168 (61f apart, entry f207 feet rising).
# Fix: EVF elbow swivel about shoulder-wrist axis (wrist/hand tracks
# bit-identical, bone lengths exact); breast high-elbow scull (tilt
# ~50, NOT vertical) + knee z narrow bell; back hip roll x~1.2 +
# advance 5f, head counter-roll + z damp; fly H2 phase-shift spine/
# pelvis (+10/+20f, gain) + two-kick leg rebuild (K1 trough f19,
# K2 f164 deeper, entry/exit arm timing untouched).
def _bell256(c, w, w2=None):
    f = np.arange(256.0)
    d = (f - c + 128) % 256 - 128
    ww = np.where(d < 0, w, w2 or w)
    x = np.clip(np.abs(d) / ww, 0, 1)
    return 0.5 * (1 + np.cos(np.pi * x)) * (np.abs(d) < ww)


def _evf_swivel(J, side, center, peak, width, width2=None):
    S, E, W = J[f"shoulder_{side}"], J[f"elbow_{side}"], J[f"wrist_{side}"]
    ax = _norm(W - S)
    sgn = 1.0 if side == "R" else -1.0
    th = np.radians(peak) * _bell256(center, width, width2) * sgn
    v = E - S
    E2 = (S + v * np.cos(th)[:, None]
          + np.cross(ax, v) * np.sin(th)[:, None]
          + ax * np.einsum("ij,ij->i", ax, v)[:, None]
          * (1 - np.cos(th))[:, None])
    J[f"elbow_{side}"] = E2
    J[f"ua_mid_{side}"] = (S + E2) / 2
    J[f"fa_mid_{side}"] = (E2 + W) / 2


def biomech_fix(stroke, J):
    if stroke == "free":
        _evf_swivel(J, "L", 89, 42, 36, 52)
        _evf_swivel(J, "R", 217, 42, 36, 52)
    elif stroke == "fly":
        _evf_swivel(J, "L", 130, 36, 28)
        _evf_swivel(J, "R", 130, 36, 28)
        def h2_shift(y, shift, gain):
            Y = np.fft.rfft(y - y.mean())
            Y2 = np.zeros_like(Y)
            Y2[2] = Y[2] * gain * np.exp(-2j * np.pi * 2 * shift / 256)
            Yr = Y.copy(); Yr[2] = 0
            return y.mean() + np.fft.irfft(Yr, 256) + np.fft.irfft(Y2, 256)
        for j, shift, gain in (("spine", 10, 1.25), ("pelvis", 20, 1.55),
                               ("hip_L", 20, 1.55), ("hip_R", 20, 1.55)):
            J[j][:, 1] = h2_shift(J[j][:, 1], shift, gain)
        yk = [(20, -0.36), (52, -0.20), (88, -0.03), (118, -0.12),
              (140, -0.24), (164, -0.43), (192, -0.10), (207, -0.03),
              (232, -0.23)]
        kk = [(20, 170), (60, 152), (95, 148), (138, 124), (164, 171),
              (198, 154), (232, 128)]
        y = _gsmooth256(_periodic_pchip(yk), 1.2)
        kap = np.radians(_gsmooth256(_periodic_pchip(kk), 1.5))
        L1 = L2 = 0.42
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            hip = J[f"hip_{side}"]
            z = sgn * 0.10 * np.ones(256)
            dist = np.sqrt(L1**2 + L2**2 - 2 * L1 * L2 * np.cos(kap))
            dy = y - hip[:, 1]; dz = z - hip[:, 2]
            dx = -np.sqrt(np.maximum(dist**2 - dy**2 - dz**2, 0.01))
            ank = np.column_stack([hip[:, 0] + dx, y, z])
            u = _norm(ank - hip)
            a = dist / 2.0
            h = np.sqrt(np.maximum(L1**2 - a**2, 0.0))
            pole = np.tile(np.array([0.0, -1.0, 0.0]), (256, 1))
            pole = _norm(pole - np.einsum("ni,ni->n", pole, u)[:, None] * u)
            knee = hip + a[:, None] * u + h[:, None] * pole
            shin = _norm(ank - knee)
            sp = np.arctan2(-shin[:, 1], -shin[:, 0])
            fp = np.clip(_gsmooth256(sp + np.radians(26.0), 2.0),
                         np.radians(-6.0), np.radians(48.0))
            fd = np.column_stack([-np.cos(fp), -np.sin(fp), np.zeros(256)])
            ulat0 = np.tile(np.array([0.0, 0.0, sgn]), (256, 1))
            sole = _norm(-sgn * np.cross(ulat0, fd))
            ulat = _norm(-sgn * np.cross(fd, sole))
            Bm = np.stack([fd, sole, ulat], axis=2)
            g = 207
            old = J[f"ankle_{side}"]
            fd_g = _norm(J[f"toe_center_{side}"] - old)[g]
            row_g = _norm(J[f"toes_out_base_{side}"]
                          - J[f"toe_big_base_{side}"])[g]
            sole_g = -sgn * _norm(np.cross(row_g, fd_g)[None])[0]
            ulat_g = -sgn * np.cross(fd_g, sole_g)
            Bg = np.stack([fd_g, sole_g, ulat_g], axis=1)
            for j in [j for j in list(J) if j.endswith(f"_{side}")
                      and ("toe" in j or "foot" in j)]:
                r_loc = Bg.T @ (J[j][g] - old[g])
                J[j] = ank + np.einsum("nij,j->ni", Bm, r_loc)
            J[f"ankle_{side}"] = ank
            J[f"knee_{side}"] = knee
    elif stroke == "breast":
        # elbow swivel removed 2027-01-01: breast_arm_fix rebuilds
        # elbow/wrist/hand (high-elbow insweep, no crossing)
        for s in ("L", "R"):
            J[f"knee_{s}"][:, 2] *= (1 - 0.20 * _bell256(160, 34))
    elif stroke == "back":
        def roll_lr(a, b):
            v = J[a] - J[b]
            return np.arctan2(v[:, 1], v[:, 2])
        theta = -0.20 * np.roll(roll_lr("hip_L", "hip_R"), -5)
        pel = J["pelvis"].copy()
        c, s = np.cos(theta), np.sin(theta)
        for j in list(J):
            if any(k in j for k in ("hip_", "knee", "ankle", "foot", "toe")):
                dy = J[j][:, 1] - pel[:, 1]
                dz = J[j][:, 2] - pel[:, 2]
                J[j][:, 1] = pel[:, 1] + dy * c - dz * s
                J[j][:, 2] = pel[:, 2] + dy * s + dz * c
        th2 = 0.30 * roll_lr("shoulder_L", "shoulder_R")
        nb = J["neckbase"].copy()
        c, s = np.cos(th2), np.sin(th2)
        for j in ("head", "headtop", "jaw", "chin"):
            if j not in J:
                continue
            dy = J[j][:, 1] - nb[:, 1]
            dz = J[j][:, 2] - nb[:, 2]
            J[j][:, 1] = nb[:, 1] + dy * c - dz * s
            J[j][:, 2] = nb[:, 2] + dy * s + dz * c
            J[j][:, 2] = nb[:, 2] + (J[j][:, 2] - nb[:, 2]) * 0.55
    return J



def pose_standard_fix(stroke, jt):
    """Pose-standard corrections (user's Gemini checklist, 2027-01-01 audit
    scripts/audit-notch/). Measured on source tracks before fix:
    - breast outsweep total width 1.76x shoulder (target ~1.5x), knee
      separation 1.83x shoulder (target ~shoulder width): scale arm z
      0.86, knee z 0.70, ankle/toe z 0.85. Timing (pull-legs-still,
      recover-hands-extended, kick, ~0.75s glide), thigh-trunk 117-121
      deg and dorsiflexion ~85-90 deg already conform, untouched.
    - fly entry |z| 0.44 = 2.0x half-shoulder (target shoulder width),
      recovery |z| 0.64 / wrist y +0.22 (target low recovery), second
      dolphin kick trough -0.33 vs first -0.40 (target 2nd strongest):
      arm z scaled 0.62 at/above surface blending to 1.0 deep (keyhole
      pull preserved), wrist y soft-capped +0.13, second downbeat
      deepened. Head-before-hands entry already conforms.
    - back face fully submerged (head mesh max y -0.013..-0.083; target
      ears in water, face out), hip already at surface, roll 44 deg,
      11/1 entry and pull elbow interior median 91-95 deg conform:
      lift head/neck ramp only.
    - free shoulder roll max 48 deg (target 30-45): rotate upper body
      about swim axis by -9% of signed roll (-> ~44 deg max).
    Feet waterline caps live in blender_full.py (DEF-length aware)."""
    J = {j: np.array(v, float) for j, v in jt.items()}
    arm_joints = [j for j in J if any(k in j for k in
                  ("elbow", "ua_mid", "wrist", "fa_mid", "palm", "thumb",
                   "index", "middle", "ring", "pinky"))]
    if stroke == "breast":
        for j in arm_joints:
            J[j][:, 2] *= 0.86
        # Frog-kick breakdown (Gemini standard, 2027-01-01 leg audit):
        # measured knee |z| 0.26 > ankle |z| 0.22 at catch (wrong order:
        # knees must be NARROWER than ankles, feet everted outside the
        # knee line), ankle interior min 103 deg (dorsiflexion shallow).
        # Knee z x0.60 (sep ~0.45 ~ shoulder width), ankle/foot/toe z
        # widened by a catch bell (55-88% cycle) to x1.30, and toe
        # joints rotated toward the shin by up to 38 deg at catch (eversion widening offsets part)
        # (dorsiflex to ~82 deg interior, agy high target 78-85), releasing to pointed toes
        # through the sweep (bell ends before whip finish ~93%).
        phase = np.arange(256) / 256.0
        def bell(c, w):
            d = np.abs((phase - c + 0.5) % 1.0 - 0.5)
            return np.exp(-(d / w) ** 2)
        catch = bell(0.72, 0.11)
        for s in ("L", "R"):
            J[f"knee_{s}"][:, 2] *= 0.53
            for j in J:
                if j.endswith(f"_{s}") and any(k in j for k in
                        ("ankle", "foot", "toe")):
                    J[j][:, 2] *= 0.85 + 0.45 * catch
            ank = J[f"ankle_{s}"]
            shin_dir = J[f"knee_{s}"] - ank
            shin_dir /= np.linalg.norm(shin_dir, axis=1, keepdims=True)
            for j in J:
                if j.endswith(f"_{s}") and ("toe" in j or "foot" in j):
                    off = J[j] - ank
                    # rotate offset toward shin_dir by catch*10deg in
                    # the plane spanned by off and shin_dir (slerp-lite)
                    u = off / np.maximum(
                        np.linalg.norm(off, axis=1, keepdims=True), 1e-9)
                    # slerp u -> shin_dir by th (perp method fails
                    # near antiparallel pointed foot)
                    cosang = np.clip(np.einsum(
                        "ni,ni->n", u, shin_dir), -1, 1)
                    ang = np.arccos(cosang)
                    th = np.minimum(np.radians(38.0) * catch, ang)
                    sinang = np.maximum(np.sin(ang), 1e-6)
                    rot = (u * (np.sin(ang - th) / sinang)[:, None] +
                           shin_dir * (np.sin(th) / sinang)[:, None])
                    J[j] = ank + rot * np.linalg.norm(
                        off, axis=1, keepdims=True)
        # YouTube whip-kick + agy yt-audit (2027-01-01): time-warp legs
        # (recovery 56-75% -> 53-70%, whip 75-94% -> 70-83% accelerating
        # snap, glide lengthened) and delay arm shoot (hands extended
        # 62% -> ~68%, kick fires ~70%: pull-breathe-kick-glide sync).
        F = np.arange(256.0)
        tau_leg = _warp(np.array([0,128,136,179,197,212,248,256.]),
                        np.array([0,128,143,192,212,241,253,256.]))
        tau_arm = (F - 8.0 * _bell(F, 173, 56)) % 256.0
        for s in ("L", "R"):
            hip = J[f"hip_{s}"]
            for j in list(J):
                if not j.endswith(f"_{s}"):
                    continue
                if any(k in j for k in ("knee", "ankle", "foot", "toe")):
                    J[j] = hip + _sample(J[j] - hip, tau_leg)
                elif j in arm_joints:
                    sh = J[f"shoulder_{s}"]
                    J[j] = sh + _sample(J[j] - sh, tau_arm)
            # Raise knees (drop 26cm -> ~17cm: heels to backside, not
            # knees to chest) + heel tuck, exact 2-bone solve, ankle
            # waterline soft-ceiling -8.5cm (heels never break surface).
            hip, knee0, ank0 = J[f"hip_{s}"], J[f"knee_{s}"].copy(), J[f"ankle_{s}"].copy()
            fc = int(np.argmin(_angle(hip, knee0, ank0)))
            Brec = _bell(F, fc, 38)
            Lth = float(np.median(np.linalg.norm(knee0 - hip, axis=1)))
            Lsh = float(np.median(np.linalg.norm(ank0 - knee0, axis=1)))
            knee_lift = knee0.copy()
            knee_lift[:, 1] += 0.16 * Brec
            knee_lift[:, 2] *= 1.0 - 0.38 * Brec
            knee_ref = hip + Lth * _norm(knee_lift - hip)
            shin0 = ank0 - knee0
            side_sgn = float(np.sign(np.median(hip[:, 2]))) or 1.0
            ank_tgt = hip + np.column_stack([
                -0.38 * np.ones(256), 0.08 * np.ones(256),
                side_sgn * 0.20 * np.ones(256)])
            ank_cand = ank0 + (0.85 * Brec)[:, None] * (ank_tgt - ank0)
            ank_cand[:, 1] = -0.085 - _softplus(-0.085 - ank_cand[:, 1], 0.015)
            knee_new = knee_ref
            ank_new = knee_new + Lsh * _norm(ank_cand - knee_new)
            f0, f1 = _norm(ank0 - knee0), _norm(ank_new - knee_new)
            for j in list(J):
                if j.endswith(f"_{s}") and any(k in j for k in ("foot", "toe")):
                    J[j] = ank_new + _swing(J[j] - ank0, f0, f1)
            J[f"knee_{s}"], J[f"ankle_{s}"] = knee_new, ank_new
            ank, knee = J[f"ankle_{s}"], J[f"knee_{s}"]
            toe = J[f"toe_big_tip_{s}"]
            phi0 = _angle(knee, ank, toe)
            Wrel = _plateau(F, fc - 34, fc - 10, 10, 10)
            phi1 = (1 - Wrel) * phi0 + Wrel * (phi0 + _softplus(115 - phi0, 4))
            Wdf = _plateau(F, fc, fc + 11, 10, 13)
            phi2 = (1 - Wdf) * phi1 + Wdf * 80.0
            Wpf = _plateau(F, fc + 24, fc + 40, 10, 14)
            phi_tgt = phi2 + Wpf * _softplus(155 - phi2, 4)
            e_sh = _norm(knee - ank)
            d_ft = _norm(toe - ank)
            axis = _norm(np.cross(d_ft, e_sh))
            dphi = np.radians(phi0 - phi_tgt)
            # eversion sign: choose rotation about shin axis moving toe outward
            def _rot(vec, ax, rad):
                ca, sa = np.cos(rad)[:, None], np.sin(rad)[:, None]
                return vec * ca + np.cross(ax, vec) * sa + ax * np.einsum("ni,ni->n", ax, vec)[:, None] * (1 - ca)
            test = _rot((toe - ank)[fc:fc+1], e_sh[fc:fc+1], np.array([0.35]))
            ev_sign = 1.0 if abs(test[0, 2]) >= abs((toe - ank)[fc, 2]) else -1.0
            psi = ev_sign * np.radians(14.0) * Wdf
            for j in list(J):
                if j.endswith(f"_{s}") and any(k in j for k in ("foot", "toe")):
                    r = _rot(J[j] - ank, axis, dphi)
                    J[j] = ank + _rot(r, e_sh, psi)
    elif stroke == "fly":
        for s in ("L", "R"):
            wy = J[f"wrist_{s}"][:, 1]
            # 0.62 at/above surface (entry/recovery width), 1.0 deep pull
            u = np.clip((-wy - 0.02) / 0.28, 0, 1)
            factor = 0.62 + 0.38 * (u * u * (3 - 2 * u))
            for j in arm_joints:
                if j.endswith(f"_{s}"):
                    J[j][:, 2] *= factor
                    cap = 0.16 if "elbow" in j or "ua_mid" in j else 0.13
                    y = J[j][:, 1]
                    J[j][:, 1] = cap - 0.03 * np.logaddexp(0, (cap - y) / 0.03)
            phase = np.arange(256) / 256.0
            def bell(c, w):
                d = np.abs((phase - c + 0.5) % 1.0 - 0.5)
                return np.exp(-(d / w) ** 2)
            # Gemini 5-stage: outsweep measured wrist |z| 0.38-0.39
            # (sep 1.78x shoulder) vs target 1.5x shoulder width:
            # extra x0.88 arm-z bell over outsweep/EVF (8-32%).
            outsweep = 1.0 - 0.12 * bell(0.20, 0.10)
            for j in arm_joints:
                if j.endswith(f"_{s}"):
                    J[j][:, 2] *= outsweep
            kick2 = bell(0.645, 0.075)   # second downbeat, strongest
            lift = bell(0.53, 0.06)
            for j in J:
                if not j.endswith(f"_{s}"):
                    continue
                if any(k in j for k in ("ankle", "foot", "toe")):
                    J[j][:, 1] += -0.085 * kick2 + 0.030 * lift
                elif "knee" in j:
                    J[j][:, 1] += -0.040 * kick2 + 0.015 * lift
    elif stroke == "back":
        # Elbow polarity (agy notch audit): source BACK elbow poles are
        # ventral (apex dot facing +0.29 vs -0.3..-0.54 other strokes),
        # inverting ua x fa. Flip the ventral component of the elbow
        # apex across the shoulder-wrist line; recompute segment mids.
        trunk = J["chest"] - J["pelvis"]
        side = J["shoulder_R"] - J["shoulder_L"]
        facing = np.cross(trunk, side)
        facing /= np.linalg.norm(facing, axis=1, keepdims=True)
        for s in ("L", "R"):
            sh, el, wr = J[f"shoulder_{s}"], J[f"elbow_{s}"], J[f"wrist_{s}"]
            axis = wr - sh
            t = np.einsum("ni,ni->n", el - sh, axis) / np.einsum(
                "ni,ni->n", axis, axis)
            proj = sh + axis * t[:, None]
            apex = el - proj
            J[f"elbow_{s}"] = el - 2.0 * np.einsum(
                "ni,ni->n", apex, facing)[:, None] * facing
            J[f"ua_mid_{s}"] = (sh + J[f"elbow_{s}"]) / 2
            J[f"fa_mid_{s}"] = (J[f"elbow_{s}"] + wr) / 2
        # Leg direction audit (2027-01-01, user query + agy high):
        # knee apex y was ALWAYS negative (mean -0.07), same sign as
        # prone freestyle. Supine flutter: patella/anterior thigh
        # faces UP, knee flexion lets the shin lag DOWNWARD on the
        # upbeat; apex must point up (+facing). Source curve copied
        # prone bend polarity. Reflect the facing component of the
        # knee apex across the hip-ankle line (same construction as
        # elbow flip above; segment lengths preserved exactly).
        for s in ("L", "R"):
            hip, knee, ank = J[f"hip_{s}"], J[f"knee_{s}"], J[f"ankle_{s}"]
            axis = ank - hip
            t = np.einsum("ni,ni->n", knee - hip, axis) / np.einsum(
                "ni,ni->n", axis, axis)
            apex = knee - (hip + axis * t[:, None])
            J[f"knee_{s}"] = knee - 2.0 * np.einsum(
                "ni,ni->n", apex, facing)[:, None] * facing
        lift = {"spine": 0.010, "chest": 0.022, "neckbase": 0.040,
                "head": 0.055, "headtop": 0.055, "jaw": 0.052, "chin": 0.050}
        for j, dy in lift.items():
            J[j][:, 1] += dy
        for j in J:
            if any(k in j for k in ("clav", "shoulder")):
                J[j][:, 1] += 0.030
            elif j in arm_joints:
                J[j][:, 1] += 0.018
        # Backstroke arm rebuild (2027-01-01, user: hand weird +
        # too fast; agy Neon-high audit scripts/back-arm-audit/ +
        # Gemini guide + YouTube Skills NT/Swim England principles).
        # Root cause of the old version: sphere-plane depth lock
        # singularity -- wrist pinned front x~0.93 drifting across
        # midline ~60f (catch dwell 0.34 m/s), then teleported 46cm
        # in 1 frame (29.8 m/s @1x, 68deg/f, L f73; R 12.5 m/s).
        # Also: underwater 65%/recovery 35% whiplash, elbow locked
        # 170deg whole recovery, elbow -0.47 (12cm deeper than
        # wrist), thumb not first at exit.
        # Rebuild: explicit landmark direction S-curve (shoulder-
        # relative unit dirs, Hermite in phase) x chord from elbow
        # profile + phased elbow pole + exact 2-bone IK. Six stages
        # (rel frames, entry=0): entry 0 straight pinky-first 11/1,
        # press 18-42 catch sinking 15-30cm elbow->~118 palm
        # forward, pull 42-100 elbow 102-108 close to body side
        # near surface (depth <=~0.34, no deep sweep, own side),
        # push 100-135 past hip palm pressing down, exit 148
        # thumb-first, recovery 148-256 (42% of arm cycle, was
        # 35%) straight soft arm vertical arc, wrist rotation
        # releasing around apex 200 to pinky-first entry.
        # Shoulder/trunk/legs unwarped: roll 30-45deg, head still
        # ears at waterline, 6-beat kick, opposition (entry frame
        # unchanged, push finish ~other entry) all preserved.
        F = np.arange(256.0)

        def _hermite(keys_t, keys_v, t):
            """Periodic cubic Hermite (finite-diff tangents)."""
            kt = np.array(keys_t, float)
            kv = np.array(keys_v, float)
            # tile for periodicity
            kt3 = np.concatenate([kt[:-1] - 256, kt, kt[1:] + 256])
            kv3 = np.concatenate([kv[:-1], kv, kv[1:]], axis=0)
            tan = np.zeros_like(kv3)
            tan[1:-1] = 0.75 * ((kv3[2:] - kv3[:-2])
                         / (kt3[2:] - kt3[:-2])[:, None])
            tan[0], tan[-1] = tan[1], tan[-2]
            idx = np.clip(np.searchsorted(kt3, t, side="right") - 1,
                          0, len(kt3) - 2)
            h = (kt3[idx + 1] - kt3[idx])[:, None]
            u = ((t - kt3[idx]) / (kt3[idx + 1] - kt3[idx]))[:, None]
            u2, u3 = u * u, u * u * u
            return ((2 * u3 - 3 * u2 + 1) * kv3[idx]
                    + (u3 - 2 * u2 + u) * h * tan[idx]
                    + (-2 * u3 + 3 * u2) * kv3[idx + 1]
                    + (u3 - u2) * h * tan[idx + 1])

        def _gsmooth(a, sigma):
            k = np.fft.rfftfreq(256) * 256
            filt = np.exp(-0.5 * (2 * np.pi * k * sigma / 256) ** 2)
            return np.fft.irfft(
                np.fft.rfft(a, axis=0) * filt[:, None], n=256, axis=0)

        for s in ("L", "R"):
            R, M0, E0 = (J[f"shoulder_{s}"], J[f"elbow_{s}"].copy(),
                         J[f"wrist_{s}"].copy())
            hip = J[f"hip_{s}"]
            f_entry = None
            for f in range(256):
                if (E0[f, 1] > 0 and E0[(f + 1) % 256, 1] <= 0
                        and E0[f, 0] > R[f, 0]):
                    f_entry = f
            L1 = float(np.median(np.linalg.norm(M0 - R, axis=1)))
            L2 = float(np.median(np.linalg.norm(E0 - M0, axis=1)))
            sgn = float(np.sign(np.median(hip[:, 2])))
            rel = (F - f_entry) % 256
            # direction landmarks (x fwd, y up, z own side)
            dir_t = [0, 18, 42, 68, 92, 115, 132, 148, 175, 200,
                     228, 256]
            dir_v = [(0.92, 0.38, 0.02), (0.95, 0.05, 0.05),
                     (0.80, -0.05, 0.22), (0.35, -0.25, 0.40),
                     (-0.15, -0.35, 0.42), (-0.65, -0.32, 0.28),
                     (-0.90, -0.24, 0.14), (-0.98, 0.02, 0.03),
                     (-0.75, 0.62, 0.05), (-0.05, 0.92, 0.02),
                     (0.68, 0.70, 0.03), (0.92, 0.38, 0.02)]
            dir_v = [(x, y, sgn * z) for x, y, z in dir_v]
            u = _norm(_hermite(dir_t, dir_v, rel))
            # elbow interior profile: soft straight recovery
            # (167->173 apex->170, never locked), pull min ~102
            elb_t = [0, 18, 42, 68, 92, 115, 132, 148, 175, 200,
                     228, 256]
            elb_v = [(v,) for v in (170, 150, 118, 92, 96, 124,
                                    156, 168, 167, 173, 170, 170)]
            theta = _hermite(elb_t, elb_v, rel)[:, 0]
            d = np.sqrt(L1**2 + L2**2
                        - 2 * L1 * L2 * np.cos(np.radians(theta)))
            E_new = R + d[:, None] * u
            # phased elbow pole (down-out underwater, back-out at
            # recovery apex so pole never parallels u)
            pole_t = [0, 42, 90, 148, 200, 256]
            pole_v = [(0.0, -0.80, 0.45), (-0.15, -0.75, 0.55),
                      (-0.25, -0.70, 0.60), (-0.15, -0.80, 0.45),
                      (-0.65, 0.0, 0.76), (0.0, -0.80, 0.45)]
            pole_v = [(x, y, sgn * z) for x, y, z in pole_v]
            p_ref = _hermite(pole_t, pole_v, rel)
            n = p_ref - np.einsum("ni,ni->n", p_ref, u)[:, None] * u
            n = _norm(n)
            for f in range(1, 256):  # sign continuity in phase order
                i, j = (f_entry + f) % 256, (f_entry + f - 1) % 256
                if n[i] @ n[j] < 0:
                    n[i] = -n[i]
            n = _norm(_gsmooth(n, 3.0))
            n = _norm(n - np.einsum("ni,ni->n", n, u)[:, None] * u)
            a = (L1**2 - L2**2 + d**2) / (2 * d)
            h = np.sqrt(np.maximum(L1**2 - a**2, 0.0))
            M_new = R + a[:, None] * u + h[:, None] * n
            # hand: source finger shape at warped source phase,
            # swing-rotated to new forearm; thumb-first exit wrist
            # rotation releasing around recovery apex (Gemini:
            # rotate wrist at highest point of vertical arc)
            src_tau = _warp(
                np.array([0, 42, 68, 92, 132, 148, 200, 256.]),
                np.array([0, 47, 90, 128, 149, 167, 212, 256.]))
            src_frame = (f_entry + src_tau[rel.astype(int)]) % 256
            E_src = _sample(E0, src_frame)
            M_src = _sample(M0, src_frame)
            f0 = _norm(E_src - M_src)
            f1 = _norm(E_new - M_new)
            hand_js = [j for j in list(J) if j.endswith(f"_{s}")
                       and any(k in j for k in
                               ("palm", "thumb", "index", "middle",
                                "ring", "pinky"))]
            for j in hand_js:
                off = _sample(J[j] - E0, src_frame)
                J[j] = E_new + _swing(off, f0, f1)

            def _rot_ax(vec, ax, rad):
                ca, sa = np.cos(rad)[:, None], np.sin(rad)[:, None]
                return (vec * ca + np.cross(ax, vec) * sa
                        + ax * np.einsum("ni,ni->n", ax, vec)[:, None]
                        * (1 - ca))

            J[f"elbow_{s}"], J[f"wrist_{s}"] = M_new, E_new
            J[f"ua_mid_{s}"] = (R + M_new) / 2
            J[f"fa_mid_{s}"] = (M_new + E_new) / 2
    elif stroke == "free":
        sh_l, sh_r = J["shoulder_L"], J["shoulder_R"]
        roll = np.arctan2(sh_r[:, 1] - sh_l[:, 1], sh_r[:, 2] - sh_l[:, 2])
        # signed roll wraps near +-pi when supine-ish; free stays prone,
        # unwrap to the branch nearest 0 deviation from horizontal line
        roll = np.where(roll > np.pi / 2, roll - np.pi,
                        np.where(roll < -np.pi / 2, roll + np.pi, roll))
        theta = 0.09 * roll  # (y,z) rotation subtracts theta from atan2(y,z) roll
        pelvis = J["pelvis"].copy()
        upper = [j for j in J if j not in ("pelvis",) and not any(
            k in j for k in ("hip_", "knee", "ankle", "foot", "toe"))]
        c, sn = np.cos(theta), np.sin(theta)
        for j in upper:
            dy = J[j][:, 1] - pelvis[:, 1]
            dz = J[j][:, 2] - pelvis[:, 2]
            J[j][:, 1] = pelvis[:, 1] + dy * c - dz * sn
            J[j][:, 2] = pelvis[:, 2] + dy * sn + dz * c
    J = biomech_fix(stroke, J)
    J = wrist_fix(stroke, J)
    if stroke == "breast":
        J = breast_arm_fix(J)
        J = breast_foot_fix(J)
    if stroke == "free":
        J = free_shoulder_fix(J)
        J = free_breath_fix(J)
        J = free_kick_fix(J, "free")
    J = offset_comp_fix(stroke, J)
    return J


def offset_comp_fix(stroke, J):
    """Mesh-offset compensation (2027-01-01, user: other strokes also
    offset, local or global? fix with vision). Measured in Blender
    (scripts/offset-audit/): the offset is GLOBAL in origin but
    DISTAL in effect. Root cause is model proportions vs the joint
    design: DEF shoulder-joint width 0.27m vs joint deltoid width
    0.42m, arm shoulder->wrist 0.606 vs 0.55m, leg hip->ankle 0.978
    vs 0.84m; trunk/head offset only 1-2cm, pelvis anchored 0,
    elbow/knee 3-8cm, wrist/ankle 7-13cm, fingertip/toe 10-20cm.
    Direction-FK retarget preserves model bone lengths, so the mesh
    hand/foot sits systematically ~6cm medial of the joint target.
    Forcing the mesh onto joint absolute positions would break the
    model proportions (and the breast prayer compensation), so only
    the technique-visible faults are pre-compensated in joint space:
    - free/free2: pull hand joint own-z min 6.5cm -> mesh crossed
      the midline 48f (crossover pull). Soft floor joint own-z
      0.14m underwater -> mesh hand stays ~7cm own-side, under the
      shoulder line. Entry/recovery (own-z >0.18) untouched.
    - fly: deep finish joint own-z min 10.2cm -> mesh 1cm (hands
      nearly touching under the body). Soft floor 0.135m when deep
      (wrist y < -0.2). Entry/recovery untouched (vision: wide
      symmetric recovery is correct butterfly).
    - back: ankle joint own-z min -1.4cm (already crossing in joint
      space) -> mesh ankle crossed 36f. Soft floor 0.05m -> feet
      stay hip-width, no scissor cross. Back wrist (mesh min own
      11cm, entry at shoulder width) untouched.
    Breast already compensated (prayer); trunk/head untouched.
    Hand/foot clusters translate rigidly, elbow/knee take 45% so
    segment angles stay natural; deltas circular-smoothed."""
    if stroke not in ("free", "fly", "back"):
        return J
    sgnL = 1.0 if stroke == "back" else -1.0

    def soft_floor_delta(own, floor, weight):
        k = 0.01
        d = k * np.log1p(np.exp(np.clip((floor - own) / k, -30, 30)))
        return _gsmooth256(d * weight, 2.0)

    for s in ("L", "R"):
        sgn = sgnL if s == "L" else -sgnL
        if stroke in ("free", "fly"):
            w = J[f"wrist_{s}"]
            own = sgn * w[:, 2]
            if stroke == "free":
                weight = 1.0 / (1.0 + np.exp(w[:, 1] / 0.04))
                delta = soft_floor_delta(own, 0.14, weight)
            else:
                weight = 1.0 / (1.0 + np.exp((w[:, 1] + 0.20) / 0.05))
                delta = soft_floor_delta(own, 0.135, weight)
            for j in list(J):
                if not j.endswith(f"_{s}"):
                    continue
                if any(k in j for k in ("wrist", "palm", "thumb", "index",
                                        "middle", "ring", "pinky")):
                    J[j][:, 2] += sgn * delta
                elif "fa_mid" in j or "elbow" in j:
                    J[j][:, 2] += sgn * 0.45 * delta
                elif "ua_mid" in j:
                    J[j][:, 2] += sgn * 0.20 * delta
        if stroke == "back":
            a = J[f"ankle_{s}"]
            own = sgn * a[:, 2]
            delta = soft_floor_delta(own, 0.05, np.ones(256))
            for j in list(J):
                if not j.endswith(f"_{s}"):
                    continue
                if any(k in j for k in ("ankle", "foot", "toe")):
                    J[j][:, 2] += sgn * delta
                elif "knee" in j:
                    J[j][:, 2] += sgn * 0.45 * delta
    return J


def main():
    meta = json.load(open(os.path.join(ROOT, "pose-meta256.json")))
    bones = bone_list()
    assert len(bones) == 62, len(bones)
    tracks, stats = {}, {}
    for stroke, frames in meta.items():
        assert len(frames) == 256
        jt = {}
        for fr in frames:
            for j, p in joints_of(fr["parts"]).items():
                jt.setdefault(j, []).append(p)
        tracks[stroke] = {j: np.round(pose_standard_fix(stroke, jt)[j], 4).tolist()
                          for j in jt}
        bl = {}
        for name, _par, a, b in bones:
            d = np.linalg.norm(np.array(tracks[stroke][b]) - np.array(tracks[stroke][a]), axis=1)
            bl[name] = {"mean_m": round(float(d.mean()), 4),
                        "std_mm": round(float(d.std() * 1000), 1)}
        stats[stroke] = bl
    # free2: 2-beat kick variant, same arm/trunk/head as free
    J2 = {j: np.array(v, float) for j, v in tracks["free"].items()}
    J2 = free_kick_fix(J2, "free2")
    tracks["free2"] = {j: np.round(J2[j], 4).tolist() for j in J2}
    bl = {}
    for name, _par, a, b in bones:
        d = np.linalg.norm(np.array(tracks["free2"][b])
                           - np.array(tracks["free2"][a]), axis=1)
        bl[name] = {"mean_m": round(float(d.mean()), 4),
                    "std_mm": round(float(d.std() * 1000), 1)}
    stats["free2"] = bl
    out = {
        "coordinate_system": "GLB Y-up, metres, swim +x, waterline y=0",
        "bones": [{"name": n, "parent": p, "head": a, "tail": b} for n, p, a, b in bones],
        "bone_count": len(bones),
        "frames_per_stroke": 256, "fps_at_1x": 64,
        "tracks": tracks, "bone_length_stats": stats,
    }
    path = os.path.join(ROOT, "organic", "joints62.json")
    with open(path, "w") as f:
        json.dump(out, f)
    print(path, os.path.getsize(path), "bytes; bones", len(bones))
    worst = sorted(
        ((stats[s][b]["std_mm"], s, b, stats[s][b]["mean_m"]) for s in stats for b in stats[s]),
        reverse=True)[:8]
    print("least stable bone lengths (std_mm, stroke, bone, mean_m):")
    for w in worst:
        print(" ", w)


if __name__ == "__main__":
    main()
