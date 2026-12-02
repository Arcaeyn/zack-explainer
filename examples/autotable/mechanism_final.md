# Final verified mechanism brief: how an automatic mahjong table works

## 0. What this brief depicts, and why

**Hero table: a Chinese 4-mouth table (四口机), 4-player 136-tile program, no auto-deal.**

- **Best-documented internals.** One CN repair manual (chuangshi.qq.com, ch. 6-8) covers it, and so do several patents (CN2339269Y, CN107050846B, CN100368041C) and two press explainers (Tencent, ThePaper). It is the mainstream type.
- **Do not label it as an AMOS REXX.** REXX uses a different (chain/drum) mechanism, and a REXX exterior with these internals would misrepresent it. If a brand is needed, adjust2000 says AMOS JP is built on a Chinese-model mechanism. The safest on-screen label is just "automatic mahjong table".
- **One JP fact is kept as an optional variant beat.** The REXX III "2 mm magnet" detail appears only in the hook list, clearly scoped to that model.

Confidence markers:
- **H**: several sources agree and the verifiers confirmed it.
- **M**: one source, or a claim that needed a qualifier.
- **L**: the sources disagree, or the point is inferred.
- **LIC**: artistic licence with no source. It is safe to change.

---

## 1. Parts and layout for the Blender model (center outward)

| # | Part | What to model | Size | Color / material | Conf. |
|---|---|---|---|---|---|
| 1 | Cabinet and top | Square table, felt top, apron body | 900 x 900 mm top, 760 mm high. Sourced tables run 80-94 cm square and 76 cm high (REXX III 94x94x76, AMOS JP2 83x83x76, Aotomo 80x80x76). Body about 200 mm deep: the REXX figure is 140 frame + 70 control box, so the CN depth is LIC. | Green or blue felt, dark wood or black apron | Dims M / body depth LIC |
| 2 | Tiles, 2 sets x 136 | Rounded-edge block: ivory face layer with printed face, colored back layer. One **small round permanent magnet** sits off-center toward the back. | Hero 40 x 29 x 21 mm. The "40" size class is sourced (CN auto tiles span about 34-56 mm, commonly 40-48, with the size number equal to length in mm). The proportions are scaled from CN2507317Y's 36x26x19 mm. Magnet about 8 mm dia x 3 mm (LIC). | Set A blue back, set B green back (blue/green per themenscave). Ivory faces. Silver magnet in the cutaway. | Size M / magnet position M / magnet size LIC |
| 3 | Center console (dice controller) | A square plug flush in the center of the felt. Dice sit under a clear cover. It rises on a central lift tube and leaves a square hole in the felt. Underneath: lift motor with crank and swing rod (or a lead screw), plus a return spring. | About 6 tile-widths per side, roughly 170 x 170 mm (CN2339269Y). Rise height about 60-80 mm (LIC; it must clear a tile). | Black or grey plastic, clear dome, small buttons | Shape and mechanism H / dome M / height LIC |
| 4 | Barrel and wash tray (洗牌大盘) | Round barrel below the hole holding a rotating disc. The disc has a **rim gear** driven by an off-center motor. Small magnets sit flush in the disc, N-up, in a ring around the rim plus 3 radial rows (GB2247006A). Fixed spring scraper strips (刮牌条) arch over the disc, and small rubber flip blocks (翻牌挡 / 牛筋块) stick up from it. | Disc about 420-450 mm dia (LIC; it must fit inside the four wall slots). Barrel wall about 60 mm high (LIC). | Light grey plastic disc, silver magnets, black rubber blocks, steel spring strips | Parts M / dims LIC |
| 5 | Tray tilt | Optional. If used, keep it very shallow (2-4 deg, LIC) or leave the disc flat. A tilt is sourced only for single-mouth tables and the 1998 patent, and with four pickups a strong tilt would not make engineering sense. | n/a | n/a | L |
| 6 | Suction wheels (吸牌磁轮) x4 | One per side at the tray rim. A wheel with magnets on its rim lifts single tiles off the disc edge. | About 80-100 mm dia (LIC) | Grey wheel, silver magnet dots | H |
| 7 | Scissor groove (剪刀槽) x4 | A twisted guide channel between the wheel and the belt. It turns each tile **back-up**. | About 120 mm long (LIC) | Grey plastic | M |
| 8 | Conveyor x4 | Inclined toothed timing belt (同步带) with a spring tensioner arm, running from the wheel up and outward to the head. A photo-eye counter sits at the entry. | About 30-35 mm wide, incline about 25-35 deg (LIC) | Black rubber belt, steel tensioner spring | H |
| 9 | Stacking head (机头) x4 | One at the top of each belt, at one end of its side. Parts: grooved cam wheel (推牌槽轮, annular groove); cushioned receiving seat (接牌座) that bobs down and up; stop block (挡牌座) with a photo eye (看牌光眼); **U-shaped push head** (推牌头); Hall sensor with a small signal magnet. | Box about 90 x 70 x 80 mm (LIC) | Grey or white plastic, steel pusher | Parts H / placement at a corner LIC |
| 10 | Storage groove (承牌槽 on 承牌板) x4 | A long channel under each wall slot, parallel to the table edge. Finished 2-high stacks sit here in a row. | Length about 510 mm (17 stacks x 29 mm plus gaps), depth just over 42 mm | Grey plastic | H (existence) / dims derived |
| 11 | Lift mechanism x4 | Below each groove: push cam, then big rocker arm (大摇臂) with push rods (推牌杆); bevel gears, then lift crank (升牌曲柄); a Hall board with two sensors and a magnet disc as the end stop. | Rocker about 200 mm, crank about 60 mm (LIC) | Steel arms, brass bevel gears | H |
| 12 | Lift strip (升牌铝条) x4 | A long aluminium bar in a narrow felt slot, one per side. It carries the wall from the groove up to the felt, and at rest it sits flush with the felt. | About 520 x 45 mm (LIC) | Brushed silver aluminium | Strip H / flush rest position M (inferred from the Wikipedia rise order) |
| 13 | Controls | Two UP/DOWN keys, a dice key at each seat, and a reset/ready lamp | n/a | n/a | M |

**Wall geometry:** 17 stacks x 2 high per side, lying face-down. The hero wall is about 500 mm long x 40 mm deep x 42 mm high. The quota is 34 tiles per seat for this program only. (H for the 136 program.)

---

## 2. The full cycle, step by step

Timings are real-world references. Screen time can be compressed; the suggested beat lengths are LIC.

| Step | What happens (animate this) | Parts in motion | Real timing / numbers | Conf. | Sources |
|---|---|---|---|---|---|
| **0. Session start** (optional, or skip) | At the very first hand nothing is prepared yet. Players load set 1, the machine stirs and stacks it, a beep sounds, then set 2 is loaded. Every hand after that uses the two-set loop. | All | First cycle is visible, not hidden | M | Taiyo p=381 (AMOS JP flow) |
| **1. Resting state during a hand** | Set B (green) is in play on the felt. Below the felt, set A (blue) is already shuffled and parked as four 17-stack, 2-high walls in the storage grooves, one under each player's edge. | Nothing moving | 2 sets x 136 tiles | H | ja.wikipedia 全自動麻雀卓; CN2339269Y; riichi.wiki; adjust2000 p17 |
| **2. Center opens** | The hand ends. A player presses **both UP/DOWN keys together**. The center console lifts on its tube (motor and crank/swing rod, or a lead screw), opening a square hole in the felt. | Center lift motor ("07" in one CN repair convention), crank or lead screw, return spring | About 1-2 s (LIC). Console about 6 tile-widths across. | H (mechanism) / M (two-key press) | CN2339269Y; CN2507317Y; chuangshi ch.7; toponemall manual / zhihu p/343441123 (CN two-key open) |
| **3. Old tiles go in** | Players sweep **all** of set B (hands, discards, the rest of the wall) into the hole. The tiles tumble into the tray below. | Tiles falling | 136 tiles. Every tile is needed (see step 9). Do not state a weight on screen: about 2 kg holds only for small JP tiles, and CN sets are heavier. | H | ja.wikipedia; CN2339269Y |
| **4. Center closes and the prepared walls rise, in one press** | One more press of the UP/DOWN key does both at once. The console drops and seals the hole, and **all four walls rise in sync**. Per side: (a) the lift strip first drops from felt level down to the groove; (b) the push cam swings the big rocker arm, and its push rods shove the whole 17-stack row sideways onto the strip at once; (c) the bevel gears turn the crank, which lifts the strip and the wall flush with the felt; (d) the Hall sensor stops it. | Lift motor "03" (one repair convention), push cam, rocker, push rods, bevel gears, crank, Hall board | Rise about 2-3 s. Lift motor about 20-25 r/min (geared). Four plates move together. | H (mechanism, sync) / M (drop-first order; one-press close plus rise) | chuangshi ch.7/8; CN2339269Y; ja.wikipedia (wall area drops first); CN manual quote "再按升降键，面板门关闭同时第一幅麻将牌升起"; sohu 394436581 |
| **5. Dice and play** | The dice spin under the clear cover. On CN tables, the first seat to press its dice key becomes dealer (an LED marks the dealer in the 1998 patent). Players break the wall **by hand**; only auto-deal or 8-mouth tables present hands. | Dice motor | Spin about 2 s (1998 CN patent). Some models vibrate the dice (AMOS JP) or use electronic dice. | M | CN2339269Y; ja.wikipedia; Taiyo p=381; CN manual (dealer by first press) |
| **6. Stir** (hidden; this runs while the new hand is played) | The tray turns slowly, driven at its rim gear by an off-center motor. Tiles slide outward. The spring scraper strips rake them, the rubber flip blocks bump and tip them, and they jostle against the barrel wall. | Tray motor "06", rim gear, scrapers, flip blocks | Keep the speed visually slow, well under 1 rev/s. One repair-book section gives about 30 r/min (0.5 rev/s); the other gives 1500 r/min, probably the motor shaft. **Never show an RPM on screen.** A 40-50 s stir is quoted for AMOS JP, which uses a Chinese-model mechanism. | H (parts) / L (speed) | chuangshi ch.7/8; Taiyo p=381; adjust2000 automa |
| **7. Flip** | Each tile's magnet meets the magnets set flush in the tray. A tile lying the wrong way is **repelled** by the suction wheel's like pole, flipped over by the tray magnets, and taken on a later pass. Magnets flip most tiles; the flip blocks, the stirring and rejection at the wheel catch the rest. | Tray magnets (rim ring and 3 radial rows), suction wheel | Not every tile flips on the first pass | M (flip by repulsion needs a permanent-magnet tile) | GB2247006A; Tencent news.qq.com 20221228A08MDR00; ThePaper 21649627; mahjong-item sikumi |
| **8. Pick up and convey** | At four points on the rim, the suction wheels grab tiles one at a time, single file. Each tile passes through the scissor groove, which twists it **back-up**, then rides the inclined timing belt up and outward toward its head. | Suction wheels x4, scissor grooves, belts, tensioners, conveyor motor "04" | Conveyor motor about 130-150 r/min (sources differ). Tiles enter the wheel face-up (chuangshi ch.8; cnpp). The intermediate orientation is disputed across sources, but all agree the walls end face-down. | H (4 wheels plus belt) / L (orientation mid-process) | chuangshi ch.7/8; Tencent; cnpp 520223; CN100368041C |
| **9. Count and quota** | A photo eye counts every tile. When a seat reaches its quota (34 = 17 stacks for this program), **its belt motor reverses and throws the surplus back into the tray**. Those tiles keep circulating until the other wheels pick them up. Nothing routes tiles between seats. The cycle completes only when every seat is full, so a missing tile means the build never finishes (alarm or stall). | Photo eyes, control board, conveyor motor reversing | The quota is set by the game program (136 gives 34 per seat; 144 gives 36; Sichuan 108 gives uneven 13/14 stacks). | H (count and reverse) / M (missing tile means no completion; this is mechanistically necessary, but the source is thin) | chuangshi ch.7 ("输送电动机立即反转"); CN100368041C; note.com takeru00022 |
| **10. Stack, one pair at a time** | At the head: the cushioned seat drops one tile height, **tile 1** slides in, and the photo eye confirms it. The seat drops again and **tile 2** slides on top. The seat lifts the pair to groove level, and the **U-shaped push head** shoves the pair into the storage groove, nudging the earlier stacks along like a train. The Hall sensor counts each stack. This repeats 17 times per side, with all four heads working in parallel. | Head motor "01", grooved cam wheel (槽轮; not a cam), receiving seat, photo eye, U push head, Hall sensor | Head motor 60 or about 99 r/min (sources differ). In the 1998 design, one motor revolution makes one stack. That gives a derived figure of about 1 s per stack, or about 17 s per side (L). | H (sequence) / L (derived rate) | CN107050846B; chuangshi ch.7/8; CN2339269Y |
| **11. Park and ready** | Four new walls (now green) sit hidden in the grooves. A ready lamp or beep signals completion, and the table waits for the next end of hand. Then the cycle repeats with the colors swapped. | Indicator lamp, buzzer | Whole CN 4-mouth build: 18-35 s (repair book). The 1998 patent says "a little over a minute", and a retail wiki says 90-120 s (M). It is usually hidden inside a hand, but not at session start or after a very short hand. | M | chuangshi ch.6; CN2339269Y; b2bwiki 712119043360653317; Taiyo p=381 / mj-news Century (beep and lamp, JP) |

**Suggested screen beats** (LIC): step 2 at 1.5 s, step 3 at 2 s, step 4 at 3 s with a slow-motion cutaway of the rocker and crank, steps 6-7 at 4 s, step 8 at 3 s, step 9 at 2 s, step 10 at 4 s (macro shot of the head), step 11 at 1.5 s.

### Optional variant beat: roller-coaster (过山车)
This is a 4-mouth table with the storage board (承牌板) removed. A door strip drops (door motor turns about 1/4 turn, then 1/4 turn back). A pull head on a **steel wire rope** drags the row up a curved track, with magnets as limit stops at both ends of the track. It jams less.
- Confidence: M.
- Sources: chuangshi ch.6/7; sohu 394436581; dzdu 625588.
- Do not put a wall angle on screen. 13.5 deg is a VEVOR lift angle, and the 30 deg retail figure is geometrically doubtful. End the wall parallel to the edge.

---

## 3. Do not show or say

- Any turntable RPM figure (disputed).
- "Every tile in every table has a magnet". Say "on magnetic tables": magnet-free patents exist (CN2621775Y suction cups; CN102309850B edge geometry), and older JP tiles used an iron plate.
- "A gate slams shut at 34" on this CN table. CN belts **reverse**; solenoid gates belong to JP and patent designs. 34 is also program-specific.
- Motor numbers (01-07) as universal labels. They come from one CN repair convention.
- A sliding center lid (JP2004113312A's lid drops), or a ring-shaped inlet for CN2507317Y (unsupported).
- Anti-standing wedges, an anti-parking center cover, or debris holes as sourced parts. They are unverified; use them only as licence.
- "This table can't tell blue from green" as a sourced fact. It is consistent with the mechanism (no source describes any color sensor), but the cited source was unverifiable.
- Tile set weight for CN tiles, and "REXX randomized in 2014".
- The pacemaker warning unless attributed ("Japanese Wikipedia warns...").
- The Solor metal-detection claim unless framed as "one brand claims".
- The drum-washer analogy shown as a horizontal drum. The analogy is Taiyo's, and the real mechanism is a vertical-axis disc.

---

## 4. The 5 most surprising verified facts (abrupt openers)

1. **The wall that rises is not the tiles you just pushed in. It was built from a second, different-colored set while you were still playing the last hand.**
   - Hook: *"The tiles are shoved into the center, but the wall that rises was built a whole hand ago."*
   - Confidence: H.
   - Sources: ja.wikipedia 全自動麻雀卓 ("2セット使い…背の色の異なるもの"); CN2339269Y ("使用两副牌交替使用"); riichi.wiki Automatic_mahjong_table.
2. **There is a small magnet hidden inside each tile (on magnetic tables), set off-center toward the back.**
   - Hook: *"Cut this tile open and there's a magnet inside."*
   - Confidence: H for magnetic tables.
   - Sources: Tencent news.qq.com/rain/a/20221228A08MDR00 ("麻将拆开来，能看到里面藏着的小磁铁"); GB2247006A ("closer to the reverse surface than the center position").
3. **Tiles that land the wrong way up are flipped by magnetic repulsion. The pickup wheel pushes them away, and the magnets in the tray flip them over for the next pass.**
   - Hook: *"This tile is upside down, so the machine literally pushes it away."*
   - Confidence: M.
   - Sources: Tencent (above); ThePaper thepaper.cn/newsDetail_forward_21649627; GB2247006A.
4. **When your side has its full 34 tiles, your conveyor belt runs backward and throws the extra tiles back into the pit.**
   - Hook: *"The moment your side has 34 tiles, the belt reverses and spits the rest back."*
   - Confidence: H for CN 4-mouth, 136 program.
   - Sources: chuangshi.qq.com/read/41807193/7 ("输送电动机立即反转"); CN100368041C; note.com/takeru00022/n/nf7b794df9989 ("規定数になると逆回転して弾き").
5. **(JP variant, AMOS REXX III only.) The table detects upside-down tiles because their magnet was moved 2 mm off-center. A sensor times the gap between seeing the tile and feeling its magnet. About half the tiles climbing the chain fall back into the pot, and pros liked that extra mixing more than the alignment itself.**
   - Hook: *"This tile is upside down, and the table knows because its magnet is 2 millimeters off-center."*
   - Confidence: M. It is single-source, and Taiyo itself says "数ミリ".
   - Sources: number.bunshun.jp/articles/-/852737; shop.taiyo-chemicals.co.jp/blog/?p=126.
   - Use it only as a labelled variant beat, because it is not the hero mechanism.

Runner-up: in 1998 one motor revolution built exactly one 2-tile stack (CN2339269Y, "电机57转动一周，正好完成一套动作").

---

## 5. Corrections applied from the verifiers

- **Dropped or neutralized:**
  - C44 mixing-simulation claim: not used, low confidence.
  - The "thicker cabinet" roller-coaster claim.
  - The 13.5 deg wall angle.
  - The 8-joker claim on the cited sources: 152 = 144 + 8 jokers is standard per mahjongwiki, but packaged American sets run 160-170 tiles.
  - The 36-44 mm CN tile range: replaced with about 34-56 mm, common 40-48 (US auto about 30-40 mm; older JP auto 26 mm, current JP 28 mm).
- **Qualified:**
  - Two sets: "usually", fully automatic tables only.
  - Magnets: magnetic tables only; repulsion requires permanent-magnet tiles.
  - Flipping catches most tiles, not all.
  - 4 pickups: "this century" for JP; one per side on CN 4-mouth.
  - Quotas and stack counts depend on the game program.
  - Build time is not always hidden.
  - Dice vibrate on some models and spin on others.
  - Motor numbering is one repair convention.
  - REXX III camera rejection: size only, not cost; BSJ tile requirement per mahjong.co.jp.
- **Fixed:**
  - Grooved wheel (槽轮), not a cam, in the head.
  - Surplus tiles recirculate rather than being routed to other seats.
  - The CN second key press closes the center and raises the walls at once.
  - The CN open is a two-key press.
  - Auto-deal tables would show about 10-11-stack walls plus a 13-tile hand block (not used in the hero).

---

## 6. Sources

- ja.wikipedia.org/wiki/全自動麻雀卓
- riichi.wiki/Automatic_mahjong_table
- m.chuangshi.qq.com/read/41807193/6, /7, /8 (CN repair manual)
- patents.google.com/patent/CN2339269Y/zh
- patents.google.com/patent/CN107050846B/zh
- patents.google.com/patent/CN100368041C/zh
- patents.google.com/patent/CN2507317Y/en
- patents.google.com/patent/GB2247006A/en
- patents.google.com/patent/CN2621775Y/en
- patents.google.com/patent/CN102309850B/en
- news.qq.com/rain/a/20221228A08MDR00
- thepaper.cn/newsDetail_forward_21649627
- cnpp.cn/focus/520223.html
- sohu.com/a/394436581_473741
- dzdu.com/thread-625588-1-1.html
- b2bwiki.baidu.com/article/712119043360653317
- themenscave.sg/blog/how-does-an-automatic-mahjong-table-works/
- shop.taiyo-chemicals.co.jp/blog/?p=381, ?p=126
- adjust2000.co.jp/html/page17.html, /html/page6.html, /mashopetc/automa.htm
- mj-news.net/column/takuzukan/2016020934148
- mahjong-item.jp/automatic-table-sikumi/
- note.com/takeru00022/n/nf7b794df9989
- number.bunshun.jp/articles/-/852737
- mahjong.co.jp/automahjongmachinetop/tile/
- amos-taiyo.com/product/amosrexx3/
- npmahjong.com/blog/best-automatic-mahjong-tables
- gardeningbeyond.com/best-automatic-mahjong-table/
- mahjongwiki.com/mahjong-setup/
- CN user manual (toponemall) / zhihu.com p/343441123: two-key open, one-press close plus rise. This was retrieved through a search summary only and is the weakest link for steps 2 and 4.