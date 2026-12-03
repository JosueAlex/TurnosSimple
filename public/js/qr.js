/**
 * TurnoSimple QR Generator (Offline Pure-JS ISO/IEC 18004 Byte-Mode QR Encoder)
 * Genera códigos QR reales y escaneables en <canvas> sin librerías externas.
 */
(function (global) {
    "use strict";

    // GF(256) log / exp tables with primitive polynomial 0x11D
    const EXP = new Uint8Array(512);
    const LOG = new Uint8Array(256);
    (function initGF() {
        let x = 1;
        for (let i = 0; i < 255; i++) {
            EXP[i] = x;
            LOG[x] = i;
            x <<= 1;
            if (x & 0x100) x ^= 0x11d;
        }
        for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
    })();

    function gfMul(a, b) {
        if (a === 0 || b === 0) return 0;
        return EXP[LOG[a] + LOG[b]];
    }

    function rsGeneratorPoly(ecCount) {
        let poly = [1];
        for (let i = 0; i < ecCount; i++) {
            const next = new Array(poly.length + 1).fill(0);
            const factor = EXP[i];
            for (let j = 0; j < poly.length; j++) {
                next[j] ^= poly[j];
                next[j + 1] ^= gfMul(poly[j], factor);
            }
            poly = next;
        }
        return poly;
    }

    function rsComputeEC(dataBytes, ecCount) {
        const gen = rsGeneratorPoly(ecCount);
        const res = new Uint8Array(dataBytes.length + ecCount);
        res.set(dataBytes);
        for (let i = 0; i < dataBytes.length; i++) {
            const coef = res[i];
            if (coef !== 0) {
                for (let j = 0; j < gen.length; j++) {
                    res[i + j] ^= gfMul(gen[j], coef);
                }
            }
        }
        return res.slice(dataBytes.length);
    }

    // Version specs for ECC Level L (single block versions 1..6)
    // [version, size, totalDataCodewords, ecCodewords, alignmentCenters]
    const VERSION_SPECS = [
        null,
        { v: 1, size: 21, dataCW: 19, ecCW: 7, align: [] },
        { v: 2, size: 25, dataCW: 34, ecCW: 10, align: [6, 18] },
        { v: 3, size: 29, dataCW: 55, ecCW: 15, align: [6, 22] },
        { v: 4, size: 33, dataCW: 80, ecCW: 20, align: [6, 26] },
        { v: 5, size: 37, dataCW: 108, ecCW: 26, align: [6, 30] },
        { v: 6, size: 41, dataCW: 136, ecCW: 18, align: [6, 34], blocks: 2 }
    ];

    function encodeByteData(utf8Bytes, spec) {
        const bits = [];
        function pushBits(val, len) {
            for (let i = len - 1; i >= 0; i--) {
                bits.push((val >>> i) & 1);
            }
        }
        // Mode indicator: Byte = 0100 (4 bits)
        pushBits(0b0100, 4);
        // Character count indicator (8 bits for versions 1..9)
        pushBits(utf8Bytes.length, 8);
        for (let i = 0; i < utf8Bytes.length; i++) {
            pushBits(utf8Bytes[i], 8);
        }
        const capacityBits = spec.dataCW * 8;
        const termLen = Math.min(4, capacityBits - bits.length);
        pushBits(0, termLen);
        while (bits.length % 8 !== 0) bits.push(0);

        const cw = new Uint8Array(spec.dataCW);
        for (let i = 0; i < bits.length; i += 8) {
            let b = 0;
            for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
            cw[i >> 3] = b;
        }
        const pads = [0xec, 0x11];
        let pIdx = 0;
        for (let i = bits.length >> 3; i < spec.dataCW; i++) {
            cw[i] = pads[pIdx];
            pIdx ^= 1;
        }

        if (spec.blocks === 2) {
            const half = spec.dataCW >> 1;
            const b1 = cw.slice(0, half);
            const b2 = cw.slice(half);
            const ec1 = rsComputeEC(b1, spec.ecCW);
            const ec2 = rsComputeEC(b2, spec.ecCW);
            const out = new Uint8Array(spec.dataCW + spec.ecCW * 2);
            let k = 0;
            for (let i = 0; i < half; i++) { out[k++] = b1[i]; out[k++] = b2[i]; }
            for (let i = 0; i < spec.ecCW; i++) { out[k++] = ec1[i]; out[k++] = ec2[i]; }
            return out;
        } else {
            const ec = rsComputeEC(cw, spec.ecCW);
            const out = new Uint8Array(cw.length + ec.length);
            out.set(cw);
            out.set(ec, cw.length);
            return out;
        }
    }

    function buildMatrix(text) {
        const encoder = new TextEncoder();
        const bytes = encoder.encode(text);
        let spec = null;
        for (let v = 1; v <= 6; v++) {
            if (bytes.length + 2 <= VERSION_SPECS[v].dataCW) {
                spec = VERSION_SPECS[v];
                break;
            }
        }
        if (!spec) {
            // Truncate safely if excessively long
            spec = VERSION_SPECS[6];
        }
        const safeBytes = bytes.slice(0, spec.dataCW - 2);
        const codewords = encodeByteData(safeBytes, spec);

        const N = spec.size;
        const modules = Array.from({ length: N }, () => new Int8Array(N)); // 0=light, 1=dark
        const isFunc = Array.from({ length: N }, () => new Uint8Array(N));

        function setFunc(r, c, dark) {
            if (r >= 0 && r < N && c >= 0 && c < N) {
                modules[r][c] = dark ? 1 : 0;
                isFunc[r][c] = 1;
            }
        }

        function drawFinder(row, col) {
            for (let dr = -1; dr <= 7; dr++) {
                for (let dc = -1; dc <= 7; dc++) {
                    const r = row + dr, c = col + dc;
                    if (r < 0 || r >= N || c < 0 || c >= N) continue;
                    const inOuter = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
                    const inRing = dr === 0 || dr === 6 || dc === 0 || dc === 6;
                    const inInner = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
                    setFunc(r, c, inOuter && (inRing || inInner));
                }
            }
        }

        drawFinder(0, 0);
        drawFinder(0, N - 7);
        drawFinder(N - 7, 0);

        // Alignment pattern (bottom-right for v >= 2)
        if (spec.align.length > 0) {
            const center = spec.align[1];
            for (let dr = -2; dr <= 2; dr++) {
                for (let dc = -2; dc <= 2; dc++) {
                    const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
                    setFunc(center + dr, center + dc, dark);
                }
            }
        }

        // Timing patterns
        for (let i = 8; i < N - 8; i++) {
            setFunc(6, i, i % 2 === 0);
            setFunc(i, 6, i % 2 === 0);
        }

        // Dark module
        setFunc(N - 8, 8, 1);

        // Reserve format info bits
        for (let i = 0; i < 9; i++) {
            if (i !== 6) {
                isFunc[8][i] = 1;
                isFunc[i][8] = 1;
            }
        }
        for (let i = 0; i < 8; i++) {
            isFunc[8][N - 1 - i] = 1;
            isFunc[N - 1 - i][8] = 1;
        }

        // Zigzag data placement with Mask 0 ((r + c) % 2 === 0)
        let bitIdx = 0;
        const totalBits = codewords.length * 8;
        let upward = true;
        for (let right = N - 1; right >= 1; right -= 2) {
            if (right === 6) right = 5;
            for (let step = 0; step < N; step++) {
                const r = upward ? (N - 1 - step) : step;
                for (let dx = 0; dx < 2; dx++) {
                    const c = right - dx;
                    if (!isFunc[r][c]) {
                        let bit = 0;
                        if (bitIdx < totalBits) {
                            bit = (codewords[bitIdx >> 3] >>> (7 - (bitIdx & 7))) & 1;
                            bitIdx++;
                        }
                        const mask = ((r + c) % 2 === 0) ? 1 : 0;
                        modules[r][c] = bit ^ mask;
                    }
                }
            }
            upward = !upward;
        }

        // Format info for ECC Level L (01) + Mask 0 (000) -> 15-bit BCH + XOR 0x5412 = 0x77C4
        const fmt = 0x77c4;
        for (let i = 0; i <= 5; i++) setFunc(8, i, (fmt >>> (14 - i)) & 1);
        setFunc(8, 7, (fmt >>> 8) & 1);
        setFunc(8, 8, (fmt >>> 7) & 1);
        setFunc(7, 8, (fmt >>> 6) & 1);
        for (let i = 0; i <= 5; i++) setFunc(5 - i, 8, (fmt >>> i) & 1);

        for (let i = 0; i <= 7; i++) setFunc(N - 1 - i, 8, (fmt >>> (14 - i)) & 1);
        for (let i = 0; i <= 7; i++) setFunc(8, N - 8 + i, (fmt >>> (7 - i)) & 1);

        return modules;
    }

    function renderQRToCanvas(canvas, text, options = {}) {
        const sizePx = options.size || 220;
        const darkColor = options.dark || "#0f172a";
        const lightColor = options.light || "#ffffff";
        const matrix = buildMatrix(text);
        const count = matrix.length;
        const quiet = 2;
        const totalModules = count + quiet * 2;
        const scale = Math.max(4, Math.floor(sizePx / totalModules));
        const realSize = totalModules * scale;

        canvas.width = realSize;
        canvas.height = realSize;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = lightColor;
        ctx.fillRect(0, 0, realSize, realSize);

        ctx.fillStyle = darkColor;
        for (let r = 0; r < count; r++) {
            for (let c = 0; c < count; c++) {
                if (matrix[r][c]) {
                    ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
                }
            }
        }
        return canvas;
    }

    global.TurnoQR = {
        render: renderQRToCanvas
    };
})(window);
