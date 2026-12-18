package io.nekohasekai.sfa.compose.component

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

@Composable
fun SnowfallOverlay(modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val isLight =
        (colors.background.red * 0.299f + colors.background.green * 0.587f + colors.background.blue * 0.114f) > 0.5f
    val controller = remember { SnowfallController() }
    var frame by remember { mutableStateOf(0L) }
    LaunchedEffect(Unit) {
        var lastNanos = 0L
        while (true) {
            withFrameNanos { now ->
                val dt =
                    if (lastNanos == 0L) {
                        0.016f
                    } else {
                        ((now - lastNanos) / 1_000_000_000.0).toFloat().coerceIn(0f, 0.05f)
                    }
                lastNanos = now
                controller.update(dt)
                frame++
            }
        }
    }
    Canvas(modifier = modifier.fillMaxSize()) {
        val token = frame
        if (token >= 0L) {
            controller.ensureSize(size.width, size.height)
            controller.draw(this, isLight)
        }
    }
}

private class Snowflake {
    var x = 0f
    var y = 0f
    var z = 0f
    var size = 0f
    var vy = 0f
    var vx = 0f
    var swayAmp = 0f
    var swayFreq = 0f
    var phase = 0f
    var alpha = 0f
    var wobble = 0f
    var sparkle = 0f
    var sparklePhase = 0f
    var near = false
    var rot = 0f
    var rotSpeed = 0f
    var branches = 2
    var shape = 0
    var stretch = 1f
    var stubby = false
    val path = Path()
}

private class SnowfallController {
    private val flakes = ArrayList<Snowflake>()
    private val random = Random(System.nanoTime().toInt())
    private var width = 0f
    private var height = 0f
    private var time = 0f
    private var baseWind = 0f
    private var prepared = false

    fun ensureSize(w: Float, h: Float) {
        if (w <= 0f || h <= 0f) return
        if (!prepared) {
            width = w
            height = h
            baseWind = random.nextInt(-65, 66).toFloat()
            val count = 55 + random.nextInt(96)
            flakes.clear()
            repeat(count) { flakes.add(createFlake(fromTop = false)) }
            prepared = true
            return
        }
        if (width != w || height != h) {
            width = w
            height = h
            for (f in flakes) {
                if (f.x > w + 80f) f.x = random.nextFloat() * w
                if (f.y > h + 20f) f.y = random.nextFloat() * h
            }
        }
    }

    private fun createFlake(fromTop: Boolean): Snowflake {
        val depth = random.nextFloat().pow(1.45f)
        val near = depth > 0.62f
        val f = Snowflake()
        f.x = random.nextFloat() * (width + 140f) - 70f
        f.y =
            if (fromTop) {
                -14f - random.nextFloat() * 55f
            } else {
                random.nextFloat() * height
            }
        f.z = 0.25f + depth * 0.75f
        f.size = 1.3f + depth * depth * 5.2f + random.nextFloat() * 1.1f
        f.vy = 16f + (1.05f - depth) * 52f + random.nextFloat() * 16f
        f.vx = (random.nextFloat() - 0.5f) * 9f
        f.swayAmp = 7f + depth * 30f
        f.swayFreq = 0.4f + random.nextFloat() * 0.75f
        f.phase = random.nextFloat() * PI.toFloat() * 2f
        f.alpha = 0.3f + depth * 0.66f
        f.wobble = 0.6f + random.nextFloat() * 1.4f
        f.sparkle =
            if (near) {
                0.12f + random.nextFloat() * 0.55f
            } else {
                0.04f + random.nextFloat() * 0.16f
            }
        f.sparklePhase = random.nextFloat() * PI.toFloat() * 2f
        f.near = near
        f.rot = random.nextFloat() * PI.toFloat() * 2f
        f.rotSpeed = (random.nextFloat() - 0.5f) * if (near) 0.75f else 1.15f
        f.branches =
            when {
                depth < 0.3f -> 1
                depth > 0.78f -> 3
                else -> 2
            }
        f.shape = random.nextInt(3)
        f.stretch = 0.86f + random.nextFloat() * 0.28f
        f.stubby = random.nextFloat() < 0.3f
        return f
    }

    fun update(dt: Float) {
        if (!prepared || width <= 0f) return
        time += dt
        val wind = baseWind / 100f * 58f +
            sin(time * 0.33f) * 16f +
            sin(time * 0.81f + 1.7f) * 9f +
            sin(time * 1.9f + 0.4f) * 4f
        for (i in flakes.indices) {
            val f = flakes[i]
            val swaySpeed = cos(time * f.swayFreq * f.wobble + f.phase) * f.swayAmp * f.swayFreq * f.wobble
            val vx = f.vx + wind * (0.35f + f.z * 0.65f) + swaySpeed * 0.35f
            val vy = f.vy + sin(time * 1.3f + f.phase) * 3f
            f.x += vx * dt
            f.y += vy * dt
            f.rot += f.rotSpeed * dt * (0.75f + f.z * 0.5f)
            if (f.x < -90f) f.x = width + 80f
            if (f.x > width + 90f) f.x = -80f
            if (f.y > height + 20f) {
                flakes[i] = createFlake(fromTop = true)
            }
        }
    }

    fun draw(scope: DrawScope, isLight: Boolean) {
        if (!prepared) return
        for (pass in 0 until 2) {
            val wantNear = pass == 1
            for (f in flakes) {
                if (f.near != wantNear) continue
                drawFlake(scope, f, isLight)
            }
        }
    }

    private fun drawFlake(scope: DrawScope, f: Snowflake, isLight: Boolean) {
        var alpha = f.alpha * if (isLight) 0.92f else 1f
        if (f.sparkle > 0f) {
            alpha *= 0.82f + 0.18f * sin(time * 2.6f + f.sparklePhase)
        }
        val lineAlpha = min(1f, alpha + if (isLight) 0.26f else 0.04f)
        val r = f.size
        val cx = f.x
        val cy = f.y
        val stretch = f.stretch
        val rot = f.rot
        val path = f.path
        path.reset()

        val simple = r < 2.0f || (f.branches == 1 && r < 3.1f)
        if (simple) {
            for (i in 0 until 6) {
                val ang = rot + i * (PI / 3.0).toFloat()
                val len = r * if (i % 2 == 0) 1f else 0.72f
                path.moveTo(cx, cy)
                path.lineTo(cx + cos(ang) * len, cy + sin(ang) * len * stretch)
            }
        } else {
            val mainLen = r * 1.05f
            val branchLen =
                r * when {
                    f.stubby -> 0.22f
                    f.shape == 1 -> 0.27f
                    f.shape == 2 -> 0.30f
                    else -> 0.36f
                }
            val branchPositions =
                when {
                    f.shape == 1 -> floatArrayOf(0.74f)
                    f.shape == 2 -> floatArrayOf(0.60f)
                    f.branches >= 3 -> floatArrayOf(0.42f, 0.68f, 0.88f)
                    f.branches == 2 -> floatArrayOf(0.48f, 0.76f)
                    else -> floatArrayOf(0.62f)
                }
            if (f.shape == 2) {
                for (i in 0 until 6) {
                    val ang = rot + i * (PI / 3.0).toFloat()
                    val hx = cx + cos(ang) * r * 0.36f
                    val hy = cy + sin(ang) * r * 0.36f * stretch
                    if (i == 0) path.moveTo(hx, hy) else path.lineTo(hx, hy)
                }
                path.close()
            }
            for (i in 0 until 6) {
                val ang = rot + i * (PI / 3.0).toFloat()
                val c = cos(ang)
                val s = sin(ang)
                val tipX = cx + c * mainLen
                val tipY = cy + s * mainLen * stretch
                path.moveTo(cx, cy)
                path.lineTo(tipX, tipY)
                for (bp in branchPositions) {
                    val bx = cx + c * mainLen * bp
                    val by = cy + s * mainLen * bp * stretch
                    val blen = branchLen * (1.08f - bp * 0.55f)
                    for (side in intArrayOf(-1, 1)) {
                        val bAng = ang + side * (PI / 3.0).toFloat()
                        path.moveTo(bx, by)
                        path.lineTo(bx + cos(bAng) * blen, by + sin(bAng) * blen * stretch)
                    }
                }
                if (f.near && r > 3.8f) {
                    val tip = r * 0.16f
                    for (side in intArrayOf(-1, 1)) {
                        val bAng = ang + side * (PI / 3.0).toFloat()
                        path.moveTo(tipX, tipY)
                        path.lineTo(tipX + cos(bAng) * tip, tipY + sin(bAng) * tip * stretch)
                    }
                }
            }
        }

        val strokeWidth =
            if (simple) {
                max(0.55f, r * 0.2f)
            } else {
                max(0.7f, min(1.65f, r * 0.13f))
            }

        if (f.near) {
            val halo =
                if (isLight) {
                    Color(0xFF567AA8).copy(alpha = alpha * 0.16f)
                } else {
                    Color(0xFFEEF6FF).copy(alpha = alpha * 0.10f)
                }
            scope.drawCircle(color = halo, radius = r * 2.3f, center = Offset(cx, cy))
        }

        if (isLight) {
            scope.drawPath(
                path = path,
                color = Color(0xFF2C4A74),
                alpha = min(0.7f, lineAlpha * 0.55f),
                style = Stroke(width = strokeWidth * 2.1f, cap = StrokeCap.Round, join = StrokeJoin.Round),
            )
        }

        val snowColor = if (isLight) Color(0xFFFCFEFF) else Color(0xFFEEF6FF)
        scope.drawPath(
            path = path,
            color = snowColor,
            alpha = lineAlpha,
            style = Stroke(width = strokeWidth, cap = StrokeCap.Round, join = StrokeJoin.Round),
        )

        if (!simple) {
            scope.drawCircle(
                color = snowColor,
                radius = max(0.65f, r * 0.11f),
                center = Offset(cx, cy),
                alpha = min(1f, lineAlpha * 0.9f),
            )
        }
    }
}
