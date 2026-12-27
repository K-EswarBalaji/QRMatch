"""Make a clean picture look like a phone photo of it. Shared by the phase 1 check and the test-collection builder."""
import cv2, numpy as np

def photo_like(img, rng, pad=(0.25, 1.0)):
    """img: grey picture; rng: random.Random; pad: border added around it, as a share of its width (small for whole posters). Put the code on a poster and damage it like a phone photo: tilt, blur, light, noise, JPEG."""
    h, w = img.shape
    pad = rng.randint(int(w * pad[0]), int(w * pad[1]))
    poster = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=rng.randint(150, 255))
    H, W = poster.shape
    j = lambda: rng.uniform(0, 0.12)
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dst = np.float32([[W * j(), H * j()], [W * (1 - j()), H * j()], [W * (1 - j()), H * (1 - j())], [W * j(), H * (1 - j())]])
    out = cv2.warpPerspective(poster, cv2.getPerspectiveTransform(src, dst), (W, H), borderValue=rng.randint(60, 200))
    out = cv2.warpAffine(out, cv2.getRotationMatrix2D((W / 2, H / 2), rng.uniform(-25, 25), 1), (W, H), borderValue=120)
    shade = np.linspace(rng.uniform(.55, 1), rng.uniform(.8, 1.1), W)[None, :]  # uneven lighting
    out = np.clip(out * shade * rng.uniform(.7, 1.0) + rng.uniform(0, 40), 0, 255)
    out = cv2.GaussianBlur(out, (0, 0), rng.uniform(.3, 1.6))
    out = np.clip(out + np.random.default_rng(rng.randint(0, 10**6)).normal(0, rng.uniform(2, 9), out.shape), 0, 255).astype(np.uint8)
    f = rng.uniform(.6, 1.3)
    out = cv2.resize(out, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(35, 85)])
    return jpg
