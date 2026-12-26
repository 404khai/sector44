# Dagger grip — how a combat knife sits in the hand

The Neuromancer's dagger uses the same grip contract as Sentinel's sword (`sword-grip.md`): the
handle crosses the palm on the heel -> web diagonal, the finger chain wraps its cross-section, and
the blade line is authored rather than left to the fist. This note records the knife-specific
sources and the numbers the dagger rig uses.

## 1. Two grips: straight and reverse

U.S. Army FM 3-25.150 *Combatives* §7-3 (D1) names the two grips the blade set is built on:

> "The best way to hold the knife is either with the straight grip or the reverse grip.
> (1) Straight Grip. Grip the knife in the strong hand by forming a 'vee' and by allowing the knife
> to fit naturally, as in gripping for a handshake. The handle should lay diagonally across the
> palm. Point the blade toward the enemy, usually with the cutting edge down.
> (2) Reverse Grip. Grip the knife with the blade held parallel with the forearm, cutting edge
> facing outward."

The two consequences for the rig:

- **Straight grip** (draw, slashes, stab, block, sheaths): the handle lies diagonally across the
  palm — the same `grip_solve.hilt_in_hand` heel-to-web frame the sword uses — and the blade leaves
  the index side of the fist. The thumb caps the butt on the pommel side (`grasp`'s thumb spiral),
  the four fingers wrap the ribbed grip.
- **Reverse / carry grip** (the live dagger while walking): the blade runs parallel to the
  forearm, cutting edge outward. In the clip the blade line is set from the solved forearm
  (`wrist - elbow`) so the edge faces away from the body and the tip never crosses the wrist.

## 2. The handle the fingers close on

The modelled dagger's `Grip` marker is at (0, -0.018, -0.026) in weapon space, the centre of the
revolver-style handle (a 30 x 36 mm raked block, 65 mm along the hilt). `DAGGER_SECTION =
(0.017, 0.021)` is the wrap section with 2 mm of pad clearance: a finger lying on the ribbed face
reads zero, one pushed through it is reported. The bolster/guard ring sits 26 mm ahead of the
`Grip` marker on the blade axis, where it cannot reach the wrist at the authored grip point
(`validate_neuromancer_animations.py`: guard vs wrist/forearm is 0.0 mm on all 25 dagger clips).

## 3. Sources

- **D1** U.S. Army, *FM 3-25.150 Combatives*, §7-3 "Bayonet/Knife" — straight and reverse grips,
  handle diagonally across the palm, blade parallel to the forearm.
  https://www.globalsecurity.org/military/library/policy/army/fm/3-25-150/ch7.htm
- **D2** *Get a Grip! A Complete Guide to Knife Grips* (SWAT Magazine, 2007) — hammer, Filipino
  and reverse grips; the spine/edge orientation and thumb capping the butt.
  https://www.swatmag.com/article/get-grip-complete-guide-knife-grips/
- **D3** U.S. Marine Corps *MCCS-BLAK-2069*, Combat Conditioning — reverse-grip slash mechanics,
  forearm parallel with the deck and palm down.
  https://www.fitness.marines.mil/Portals/211/Docs/Black%20Belt.pdf
