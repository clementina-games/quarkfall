; ===========================================================================
; QUARKFALL - a falling-formation block shooter for Clementina.
;
; Formations of coloured blocks descend from the top of the well. Shoot
; blocks up from your ship: a shot sticks under the first block it meets.
; Complete any group of blocks into a solid rectangle (2x2 or larger) and it
; collapses. Clear every formation of the stage before a block reaches the
; ship's row.
;
; The BASIC loader (generated BOOT.BAS) loads the level bank and BRUNs this
; image, which takes over the machine and loads its assets from the card.
;
; Video use
;   CHR 0 UI font/panel   CHR 1 logo        CHR 2 zone 1 blocks
;   CHR 3 title space     CHR 4 sprites     CHR 5 zone 2   CHR 6 zone 3
;   Background: viewport mode 2 (40 x 50 cells, tables 0 and 2), scrolled
;   vertically; the well is columns 3-18. The overlay holds the frame and HUD.
; ===========================================================================
.setcpu "65C02"
.include "clementina.inc"
.include "assets.inc"
.include "game.inc"
.import __BSS_RUN__, __BSS_SIZE__
.import level_table
.export game_start

; ---------------------------------------------------------------------------
; Zero page
; ---------------------------------------------------------------------------
.segment "ZEROPAGE"
ptr:      .res 2
ptr2:     .res 2
gp:       .res 2          ; grid row pointer
np:       .res 2          ; neighbor row pointer
sptr:     .res 2          ; string pointer
lvl_ptr:  .res 2          ; next formation row to emit
vaddr:    .res 3          ; MIA address for vw_seek
t0:       .res 1
t1:       .res 1
t2:       .res 1
t3:       .res 1
t4:       .res 1
t5:       .res 1
cp:       .res 1          ; cell row (plane row 0-49)
cc:       .res 1          ; cell column (0-15)
pad:      .res 1
padnew:   .res 1
padprev:  .res 1
frame:    .res 1
rng:      .res 1

; ---------------------------------------------------------------------------
; Variables
; ---------------------------------------------------------------------------
.segment "BSS"
grid:       .res PLANE_ROWS * FIELD_W
qrow:       .res 256
qcol:       .res 256

state:      .res 1
timer:      .res 2
stage:      .res 1        ; 0-11
sel_stage:  .res 1
menu_item:  .res 1
lives:      .res 1
zone:       .res 1
field_pal:  .res 1
score:      .res 4        ; BCD, low byte first (8 digits)
hiscore:    .res 4
pts:        .res 2
bcd:        .res 3
paused:     .res 1

scroll_f:   .res 1        ; scroll Y, 8.8 fixed point (0-399 px)
scroll_y:   .res 2
speed:      .res 2        ; 8.8 px per frame
top_row:    .res 1        ; plane row at the top of the screen
emitted:    .res 1        ; formation rows emitted
rows_total: .res 1
blocks:     .res 2        ; blocks in the field (not clearing)
prog_acc:   .res 1
prog_cells: .res 1
rushing:    .res 1
warn:       .res 1
warn_timer: .res 1

ship_col:   .res 1
ship_x:     .res 1        ; pixel x of the nose column (left edge)
ship_tx:    .res 1
fire_cd:    .res 1
move_cd:    .res 1        ; frames until held left/right repeats
dead:       .res 1        ; 0 alive, else death timer
aim_y:      .res 1        ; $FF hidden

b_on:       .res MAX_BULLETS
b_col:      .res MAX_BULLETS
b_y:        .res MAX_BULLETS

c_timer:    .res MAX_CLEARS
c_top:      .res MAX_CLEARS
c_h:        .res MAX_CLEARS
c_c0:       .res MAX_CLEARS
c_w:        .res MAX_CLEARS
flash_tile: .res 1

p_life:     .res MAX_PARTS
p_x:        .res MAX_PARTS
p_y:        .res MAX_PARTS
p_dx:       .res MAX_PARTS
p_dy:       .res MAX_PARTS
p_tile:     .res MAX_PARTS
p_pal:      .res MAX_PARTS

spr_t:      .res NUM_SPRITES
spr_xl:     .res NUM_SPRITES
spr_xh:     .res NUM_SPRITES
spr_y:      .res NUM_SPRITES
spr_a:      .res NUM_SPRITES
spr_on:     .res NUM_SPRITES

sfx_on:     .res 1
song_now:   .res 1        ; $FF none
rect_w:     .res 1
rect_h:     .res 1
fq_n:       .res 1
fq_h:       .res 1
f_minv:     .res 1
f_maxv:     .res 1
f_minc:     .res 1
f_maxc:     .res 1
f_over:     .res 1
f_base:     .res 1
area:       .res 2
numbuf:     .res 12
title_scroll: .res 2
orb_phase:  .res 1
shimmer:    .res 1

; ---------------------------------------------------------------------------
.segment "CODE"
; ---------------------------------------------------------------------------
game_start:
        sei
        cld
        ldx #$FF
        txs
        ; clear BSS
        lda #<__BSS_RUN__
        sta ptr
        lda #>__BSS_RUN__
        sta ptr+1
        ldx #>__BSS_SIZE__
        ldy #0
        lda #0
@pages: cpx #0
        beq @tail
@pg:    sta (ptr),y
        iny
        bne @pg
        inc ptr+1
        dex
        bra @pages
@tail:  cpy #<__BSS_SIZE__
        beq @done
        sta (ptr),y
        iny
        bra @tail
@done:  cli
        lda #1                  ; the level data lives in CPU bank 1
        sta VIA_ORA
        lda #$A7
        sta rng
        lda #$FF
        sta song_now
        ; default high score 10000
        lda #$01
        sta hiscore+2
        jsr vw_init
        jsr load_assets
        jmp title_screen

; ---------------------------------------------------------------------------
; Asset loading: everything is loaded once at start up.
; ---------------------------------------------------------------------------
load_assets:
        SetLayers #0
        Load PAL_MAIN
        UsePalettes PAL_MAIN
        Load CHR_UI
        UseTileset CHR_UI, #0
        Load CHR_LOGO
        UseTileset CHR_LOGO, #1
        Load CHR_ZONE1
        UseTileset CHR_ZONE1, #2
        Load CHR_SPACE
        UseTileset CHR_SPACE, #3
        Load CHR_SPRITES
        UseTileset CHR_SPRITES, #4
        Load CHR_ZONE2
        UseTileset CHR_ZONE2, #5
        Load CHR_ZONE3
        UseTileset CHR_ZONE3, #6
        Load OVL_TITLE
        Load OVL_HUD
        Load OVL_ENDING
        Load BG_STARS
        Load SONG_TITLE
        Load SONG_STAGE1
        Load SONG_STAGE2
        Load SONG_STAGE3
        Load SONG_CLEAR
        Load SONG_GAMEOVER
        Load SONG_ENDING
        Load SFX_SHOOT
        Load SFX_STICK
        Load SFX_CLEAR
        Load SFX_EXPLODE
        Load SFX_START
        Load SFX_MOVE
        Load SFX_WARN
        SetSpriteCount #NUM_SPRITES
        rts

; ---------------------------------------------------------------------------
; MIA write window: descriptor VW_ID in window B, write-step 1.
; ---------------------------------------------------------------------------
vw_init:
        jsr mia_wait
        lda #VW_ID
        sta IDXB_SELECT
        lda #CFG_IDXB_FLAGS
        sta CFG_SELECT
        lda #(1 << IDX_FLAG_W_STP_ENA)
        sta CFG_PORT
        lda #CFG_IDXB_STP_L
        sta CFG_SELECT
        lda #1
        sta CFG_PORT
        lda #CFG_IDXB_STP_H
        sta CFG_SELECT
        stz CFG_PORT
        rts

mia_wait:
        lda STATUS_L
        and #(MIA_STAT_CMD_RUNNING | MIA_STAT_DMA_RUNNING)
        bne mia_wait
        rts

; Points window B at vaddr. Afterwards each STA IDXB_PORT writes one byte.
vw_seek:
        jsr mia_wait
        lda #VW_ID
        sta IDXB_SELECT
        lda #CFG_IDXB_ADDR_H
        sta CFG_SELECT
        lda vaddr+2
        sta CFG_PORT
        lda #CFG_IDXB_ADDR_M
        sta CFG_SELECT
        lda vaddr+1
        sta CFG_PORT
        lda #CFG_IDXB_ADDR_L
        sta CFG_SELECT
        lda vaddr
        sta CFG_PORT
        rts

; ---------------------------------------------------------------------------
; Random numbers: 8-bit Galois LFSR. A = next value.
; ---------------------------------------------------------------------------
random:
        lda rng
        asl
        bcc @nx
        eor #$1D
@nx:    sta rng
        rts

; ---------------------------------------------------------------------------
; Input: pad = held bits, padnew = bits pressed this frame.
; ---------------------------------------------------------------------------
read_input:
        ReadPad #0
        sta pad
        lda padprev
        eor #$FF
        and pad
        sta padnew
        lda pad
        sta padprev
        rts

; ---------------------------------------------------------------------------
; Overlay text. X = column, Y = row, A = palette, sptr = zero-terminated text.
; ---------------------------------------------------------------------------
print:
        sta t2
        stx t0
        sty t1
        lda #<OV_NT
        ldx #>OV_NT
        jsr ov_addr
        jsr vw_seek
        ldy #0
@t:     lda (sptr),y
        beq @attr
        sta IDXB_PORT
        iny
        bra @t
@attr:  sty t3
        lda #<OV_AT
        ldx #>OV_AT
        jsr ov_addr
        jsr vw_seek
        ldy t3
        beq @x
        lda t2
@a:     sta IDXB_PORT
        dey
        bne @a
@x:     rts

; vaddr = $01xxxx base (A/X low/mid) + row t1 * 40 + column t0
ov_addr:
        sta vaddr
        stx vaddr+1
        lda #1
        sta vaddr+2
        ldy t1
        clc
        lda vaddr
        adc ov_row_lo,y
        sta vaddr
        lda vaddr+1
        adc ov_row_hi,y
        sta vaddr+1
        clc
        lda vaddr
        adc t0
        sta vaddr
        bcc :+
        inc vaddr+1
:       rts

; Fills an overlay rectangle. t0 col, t1 row, t3 width, t4 height, A tile, X palette.
ov_fill:
        sta t2
        stx t5
@row:   lda #<OV_NT
        ldx #>OV_NT
        jsr ov_addr
        jsr vw_seek
        ldy t3
        lda t2
@a:     sta IDXB_PORT
        dey
        bne @a
        lda #<OV_AT
        ldx #>OV_AT
        jsr ov_addr
        jsr vw_seek
        ldy t3
        lda t5
@b:     sta IDXB_PORT
        dey
        bne @b
        inc t1
        dec t4
        bne @row
        rts

; Clears the whole overlay to transparent tile 0.
ov_clear:
        stz t0
        stz t1
        lda #40
        sta t3
        lda #25
        sta t4
        lda #0
        ldx #0
        jmp ov_fill

; Writes the BCD number in bcd area (numbuf digits) - helpers
; Prints the 4-byte BCD at (ptr) as 8 digits at X/Y with palette A.
print_bcd4:
        pha
        phx
        phy
        ldx #0
        ldy #3
@d:     lda (ptr),y
        lsr
        lsr
        lsr
        lsr
        ora #'0'
        sta numbuf,x
        inx
        lda (ptr),y
        and #$0F
        ora #'0'
        sta numbuf,x
        inx
        dey
        bpl @d
        stz numbuf,x
        lda #<numbuf
        sta sptr
        lda #>numbuf
        sta sptr+1
        ply
        plx
        pla
        jmp print

; Prints A (0-99 binary) as two digits at X/Y, palette in t4 (preserved).
print_2d:
        phx
        phy
        ldx #0
@tens:  cmp #10
        bcc @ones
        sbc #10
        inx
        bra @tens
@ones:  ora #'0'
        sta numbuf+1
        txa
        ora #'0'
        sta numbuf
        stz numbuf+2
        lda #<numbuf
        sta sptr
        lda #>numbuf
        sta sptr+1
        ply
        plx
        lda t4
        jmp print

; ---------------------------------------------------------------------------
; Sprites: a RAM table flushed to OAM once per frame.
; ---------------------------------------------------------------------------
hide_all_sprites:
        ldx #NUM_SPRITES-1
@h:     stz spr_on,x
        dex
        bpl @h
        rts

flush_sprites:
        lda #<OAM_BASE
        sta vaddr
        lda #>OAM_BASE
        sta vaddr+1
        lda #^OAM_BASE
        sta vaddr+2
        jsr vw_seek
        ldx #0
@s:     lda spr_t,x
        sta IDXB_PORT
        lda spr_xl,x
        sta IDXB_PORT
        lda spr_y,x
        sta IDXB_PORT
        lda spr_a,x
        sta IDXB_PORT
        lda spr_on,x
        beq @off
        lda spr_xh,x
        and #3
        sta IDXB_PORT
        inx
        cpx #NUM_SPRITES
        bne @s
        rts
@off:   lda #8
        sta IDXB_PORT
        inx
        cpx #NUM_SPRITES
        bne @s
        rts

; X = sprite, A = tile, t0 = x low, t1 = x high, t2 = y, t3 = attr
set_sprite:
        sta spr_t,x
        lda t0
        sta spr_xl,x
        lda t1
        sta spr_xh,x
        lda t2
        sta spr_y,x
        lda t3
        sta spr_a,x
        lda #1
        sta spr_on,x
        rts

; ---------------------------------------------------------------------------
; Music and sound effects
; ---------------------------------------------------------------------------
; A = song number (SONG_* order below)
play_song:
        pha
        jsr stop_song
        jsr sfx_stop
        pla
        sta song_now
        asl
        tax
        jmp (song_play_tab,x)
stop_song:
        lda song_now
        cmp #$FF
        beq @x
        lda #$FF
        sta song_now
        StopSong SONG_TITLE     ; every song uses all four voices
@x:     rts

ps_title:  PlaySong SONG_TITLE
           rts
ps_stage1: PlaySong SONG_STAGE1
           rts
ps_stage2: PlaySong SONG_STAGE2
           rts
ps_stage3: PlaySong SONG_STAGE3
           rts
ps_clear:  PlaySong SONG_CLEAR
           rts
ps_over:   PlaySong SONG_GAMEOVER
           rts
ps_ending: PlaySong SONG_ENDING
           rts

; A = effect number
sfx_play:
        pha
        jsr sfx_stop
        pla
        asl
        tax
        lda #1
        sta sfx_on
        jmp (sfx_play_tab,x)
sfx_stop:
        lda sfx_on
        beq @x
        stz sfx_on
        StopSound #SFX_VOICE
@x:     rts
sfx_tick:
        lda sfx_on
        beq @x
        TickSound #SFX_VOICE
        sta sfx_on
@x:     rts

sp_shoot:   PlaySound SFX_SHOOT, #SFX_VOICE
            rts
sp_stick:   PlaySound SFX_STICK, #SFX_VOICE
            rts
sp_clear:   PlaySound SFX_CLEAR, #SFX_VOICE
            rts
sp_explode: PlaySound SFX_EXPLODE, #SFX_VOICE
            rts
sp_start:   PlaySound SFX_START, #SFX_VOICE
            rts
sp_move:    PlaySound SFX_MOVE, #SFX_VOICE
            rts
sp_warn:    PlaySound SFX_WARN, #SFX_VOICE
            rts

; ---------------------------------------------------------------------------
; Frame pacing
; ---------------------------------------------------------------------------
next_frame:
        jsr flush_sprites
        jsr sfx_tick
        WaitTick
        inc frame
        jmp read_input

; Waits A frames (sprites keep flushing).
wait_frames:
        sta t5
@w:     jsr next_frame
        dec t5
        bne @w
        rts

; ===========================================================================
; TITLE SCREEN
; ===========================================================================
title_screen:
        SetLayers #0
        jsr hide_all_sprites
        jsr flush_sprites
        SetViewport #2, #0
        SetChrBanks #3, #3, #0, #1, #4
        DrawScreen BG_STARS, #0, #0, #0
        DrawScreen BG_STARS, #0, #25, #2
        ShowOverlay OVL_TITLE
        stz title_scroll
        stz title_scroll+1
        SetScroll #0, title_scroll
        lda #MIA_VIDEO_LAYER_BACKGROUND | MIA_VIDEO_LAYER_OVERLAY | MIA_VIDEO_LAYER_SPRITES
        sta t0
        SetLayers t0
        lda #SONG_N_TITLE
        jsr play_song
        stz menu_item
        jsr title_draw_menu
        ; high score
        lda #<hiscore
        sta ptr
        lda #>hiscore
        sta ptr+1
        ldx #20
        ldy #18
        lda #0
        jsr print_bcd4
@loop:  jsr next_frame
        ; starfield drifts down
        sec
        lda title_scroll
        sbc #1
        sta title_scroll
        lda title_scroll+1
        sbc #0
        sta title_scroll+1
        bpl @sok
        lda #<399
        sta title_scroll
        lda #>399
        sta title_scroll+1
@sok:   lda frame
        and #1
        bne @noscr
        SetScroll #0, title_scroll
@noscr: jsr title_orbs
        jsr title_shimmer
        ; menu
        lda padnew
        and #CL_PAD_UP | CL_PAD_DOWN
        beq @nomove
        lda menu_item
        eor #1
        sta menu_item
        lda #SFX_N_MOVE
        jsr sfx_play
@nomove:
        lda menu_item
        beq @nosel
        lda padnew
        and #CL_PAD_LEFT
        beq @nl
        lda sel_stage
        beq @nl
        dec sel_stage
        jsr title_stage_changed
@nl:    lda padnew
        and #CL_PAD_RIGHT
        beq @nosel
        lda sel_stage
        cmp #LEVEL_COUNT-1
        bcs @nosel
        inc sel_stage
        jsr title_stage_changed
@nosel: lda padnew
        and #CL_PAD_START | CL_PAD_A
        bne :+
        jmp @loop
:       jmp new_game

title_stage_changed:
        lda #SFX_N_MOVE
        jsr sfx_play
title_draw_menu:
        lda sel_stage
        inc a
        stz t4
        ldx #22
        ldy #14
        jsr print_2d
        ; zone name
        lda sel_stage
        lsr
        lsr
        tax
        lda zone_name_lo,x
        sta sptr
        lda zone_name_hi,x
        sta sptr+1
        ldx #15
        ldy #15
        lda #2
        jmp print

; Cursor and three orbiting quarks.
title_orbs:
        ; cursor
        lda #104
        sta t0
        stz t1
        lda menu_item
        asl
        asl
        asl
        asl
        clc
        adc #96
        sta t2
        lda frame
        and #16
        beq :+
        inc t0
:       lda #12
        sta t3
        ldx #SPR_CURSOR
        lda #11
        jsr set_sprite
        inc orb_phase
        ldx #0
@orb:   stx t5
        lda orb_phase
        clc
        adc orb_off,x
        tay
        ; x = 160 + cos*110/128 (signed)
        lda sin_tab+64,y        ; cosine
        jsr scale_110
        clc
        adc #<(160-4)
        sta t0
        lda t4
        adc #>(160-4)
        sta t1
        lda sin_tab,y
        cmp #$80
        ror                     ; /2 signed -> +-64
        cmp #$80
        ror                     ; +-32
        clc
        adc #108
        sta t2
        ldx t5
        lda orb_pal,x
        sta t3
        lda #32
        pha
        txa
        clc
        adc #SPR_ORBS
        tax
        pla
        jsr set_sprite
        ldx t5
        inx
        cpx #3
        bne @orb
        rts

; A = signed value -128..127; returns A = low, t4 = high of A*110/128 (signed 16-bit)
scale_110:
        sta t3
        ; approx A - A/8 (= 0.875) ; enough for an ellipse
        cmp #$80
        ror
        cmp #$80
        ror
        cmp #$80
        ror
        sta t2
        lda t3
        sec
        sbc t2
        stz t4
        cmp #$80
        bcc :+
        dec t4
:       rts

; The logo's letters glint one after another.
title_shimmer:
        lda frame
        and #3
        bne @x
        inc shimmer
        lda shimmer
        cmp #48
        bcc :+
        stz shimmer
:       ; restore previous letter palette rotation by recoloring logo rows
        ; letter index = shimmer/2 (0..23); only 0..8 are letters
        lda shimmer
        lsr
        sta t5
        ldx #0
@letter:
        stx t3
        lda logo_pal,x
        cpx t5
        bne :+
        lda #7                  ; glinting letter: cyan
:       ora #$80                ; alternate CHR (logo bank)
        sta t2
        txa
        asl
        asl
        clc
        adc #2
        sta t0                  ; column
        lda #2
        sta t1                  ; row
        lda #4
        sta t4
@row:   lda #<OV_AT
        ldx #>OV_AT
        jsr ov_addr
        jsr vw_seek
        lda t2
        sta IDXB_PORT
        sta IDXB_PORT
        sta IDXB_PORT
        sta IDXB_PORT
        inc t1
        dec t4
        bne @row
        ldx t3
        inx
        cpx #9
        bne @letter
@x:     rts

; ===========================================================================
; GAME
; ===========================================================================
new_game:
.ifdef DEBUG_ENDING
        jmp ending
.endif
        lda #SFX_N_START
        jsr sfx_play
        lda sel_stage
        sta stage
        lda #3
        sta lives
        stz score
        stz score+1
        stz score+2
        stz score+3
start_stage:
        SetLayers #0
        jsr hide_all_sprites
        jsr flush_sprites
        ; zone
        lda stage
        lsr
        lsr
        sta zone
        tax
        lda zone_fieldpal,x
        sta field_pal
        lda zone_chr,x
        sta t0
        SetChrBanks t0, t0, #0, #1, #4
        SetViewport #2, #0
        SetScroll #0, #0
        ShowOverlay OVL_HUD
        jsr init_field
        jsr hud_all
        lda #MIA_VIDEO_LAYER_BACKGROUND | MIA_VIDEO_LAYER_OVERLAY | MIA_VIDEO_LAYER_SPRITES
        sta t0
        SetLayers t0
        ldx zone
        lda zone_song,x
        jsr play_song
        ; stage intro box
        jsr msg_box
        lda #<txt_stage
        sta sptr
        lda #>txt_stage
        sta sptr+1
        ldx #7
        ldy #10
        lda #0
        jsr print
        lda stage
        inc a
        stz t4
        ldx #13
        ldy #10
        jsr print_2d
        ldx zone
        lda zone_name_lo,x
        sta sptr
        lda zone_name_hi,x
        sta sptr+1
        ldx #5
        ldy #12
        lda #2
        jsr print
        jsr draw_ship_sprites
        lda #90
        jsr wait_frames
        lda #<txt_ready
        sta sptr
        lda #>txt_ready
        sta sptr+1
        ldx #5
        ldy #12
        lda #0
        jsr print
        lda #SFX_N_START
        jsr sfx_play
        lda #50
        jsr wait_frames
        jsr msg_clear
        jmp game_loop

; Draws/clears the message box in the middle of the well.
msg_box:
        lda #4
        sta t0
        lda #9
        sta t1
        lda #14
        sta t3
        lda #5
        sta t4
        lda #19
        ldx #0
        jmp ov_fill
msg_clear:
        lda #3
        sta t0
        lda #9
        sta t1
        lda #16
        sta t3
        lda #5
        sta t4
        lda #0
        ldx #0
        jmp ov_fill

; ---------------------------------------------------------------------------
; Field set up for the current stage.
; ---------------------------------------------------------------------------
init_field:
        ; grid empty
        ldx #0
@g:     stz grid,x
        stz grid+256,x
        stz grid+512,x
        inx
        bne @g
        ; zero rest (grid is 800 bytes: 0..767 above, 768..799 here)
        ldx #31
@g2:    stz grid+768,x
        dex
        bpl @g2
        ldx #MAX_BULLETS-1
@b:     stz b_on,x
        dex
        bpl @b
        ldx #MAX_CLEARS-1
@c:     stz c_timer,x
        dex
        bpl @c
        ldx #MAX_PARTS-1
@p:     stz p_life,x
        dex
        bpl @p
        stz blocks
        stz blocks+1
        stz emitted
        stz prog_acc
        stz prog_cells
        stz dead
        stz warn
        stz paused
        stz rushing
        lda #7
        sta ship_col
        lda #FIELD_X+7*8
        sta ship_x
        sta ship_tx
        lda #$FF
        sta aim_y
        ; formation data
        lda stage
        asl
        asl
        clc
        adc stage               ; *5
        tax
        lda level_table,x
        sta lvl_ptr
        lda level_table+1,x
        sta lvl_ptr+1
        lda level_table+2,x
        sta rows_total
        lda level_table+3,x
        sta speed
        stz speed+1
        ; scroll starts at 0: rows 0-24 visible; row 49 is filled first
        stz scroll_f
        stz scroll_y
        stz scroll_y+1
        stz top_row
        ; paint the background: side columns solid, the well empty
        jsr paint_sides
        ldx #0
@r:     stx cp
        jsr draw_row
        ldx cp
        inx
        cpx #PLANE_ROWS
        bne @r
        lda #PLANE_ROWS-1
        jsr emit_row
        rts

; Solid panel tile on BG columns 0-2 and 19-39 of tables 0 and 2.
paint_sides:
        stz t0                  ; table index 0 or 2
@tab:   stz t1                  ; row
@row:   ; address of row start in this table
        lda t0
        tax
        lda t1
        tay
        ; vaddr = BG_NT + table*1000 + row*40
        clc
        lda #<BG_NT
        adc tab_off_lo,x
        sta ptr
        lda #>BG_NT
        adc tab_off_hi,x
        sta ptr+1
        clc
        lda ptr
        adc ov_row_lo,y
        sta ptr
        lda ptr+1
        adc ov_row_hi,y
        sta ptr+1
        ; tiles
        lda ptr
        sta vaddr
        lda ptr+1
        sta vaddr+1
        stz vaddr+2
        jsr vw_seek
        ldx #40
        lda #4
@t:     sta IDXB_PORT
        dex
        bne @t
        ; attributes (+ 8000 - wait: BG_AT - BG_NT = $1F40)
        clc
        lda ptr
        adc #<(BG_AT-BG_NT)
        sta vaddr
        lda ptr+1
        adc #>(BG_AT-BG_NT)
        sta vaddr+1
        jsr vw_seek
        ldx #40
        lda #1
@a:     sta IDXB_PORT
        dex
        bne @a
        inc t1
        lda t1
        cmp #25
        bne @row
        lda t0
        bne @x
        lda #2
        sta t0
        bra @tab
@x:     rts

; ---------------------------------------------------------------------------
; Grid cells
; ---------------------------------------------------------------------------
; Sets gp to grid row cp.
row_ptr:
        ldy cp
        lda grow_lo,y
        sta gp
        lda grow_hi,y
        sta gp+1
        rts

; Draws cell (cp, cc) from the grid.
draw_cell:
        jsr row_ptr
        ldy cc
        lda (gp),y
        bne @block
        ; empty: background variant
        lda cp
        asl
        asl
        asl
        asl
        clc
        adc cc
        tax
        lda star_tab,x
        sta t0
        lda field_pal
        sta t1
        bra @write
@block: bmi @flash
        and #7
        sta t4                  ; color
        clc
        adc #2
        sta t1                  ; palette 3-9
        stz t0                  ; mask
        ; north
        ldx cp
        lda prev_row,x
        tax
        lda grow_lo,x
        sta np
        lda grow_hi,x
        sta np+1
        lda (np),y
        and #$87
        cmp t4
        bne :+
        lda #1
        tsb t0
:       ; south
        ldx cp
        lda next_row,x
        tax
        lda grow_lo,x
        sta np
        lda grow_hi,x
        sta np+1
        lda (np),y
        and #$87
        cmp t4
        bne :+
        lda #4
        tsb t0
:       ; east
        cpy #FIELD_W-1
        bcs :+
        iny
        lda (gp),y
        dey
        and #$87
        cmp t4
        bne :+
        lda #2
        tsb t0
:       ; west
        cpy #0
        beq :+
        dey
        lda (gp),y
        iny
        and #$87
        cmp t4
        bne :+
        lda #8
        tsb t0
:       lda t0
        clc
        adc #16
        sta t0
        bra @write
@flash: and #7
        clc
        adc #2
        sta t1
        lda flash_tile
        sta t0
@write: ldx cp
        clc
        lda nt_row_lo,x
        adc cc
        sta vaddr
        lda nt_row_hi,x
        adc #0
        sta vaddr+1
        stz vaddr+2
        jsr vw_seek
        lda t0
        sta IDXB_PORT
        ldx cp
        clc
        lda at_row_lo,x
        adc cc
        sta vaddr
        lda at_row_hi,x
        adc #0
        sta vaddr+1
        jsr vw_seek
        lda t1
        sta IDXB_PORT
        rts

; Draws plane row cp (16 cells). Keeps cp.
draw_row:
        stz cc
@c:     jsr draw_cell
        inc cc
        lda cc
        cmp #FIELD_W
        bne @c
        rts

; Redraws (cp, cc) and its four neighbors. Keeps cp, cc.
draw_around:
        jsr draw_cell
        lda cp
        pha
        tax
        lda prev_row,x
        sta cp
        jsr draw_cell
        pla
        pha
        tax
        lda next_row,x
        sta cp
        jsr draw_cell
        pla
        sta cp
        lda cc
        beq :+
        dec cc
        jsr draw_cell
        inc cc
:       lda cc
        cmp #FIELD_W-1
        beq :+
        inc cc
        jsr draw_cell
        dec cc
:       rts

; Writes the next formation row (or an empty row) into plane row A, draws it
; and the row below it (whose top edges may now join).
emit_row:
        sta cp
        jsr row_ptr
        lda emitted
        cmp rows_total
        bcs @empty
        ldy #0
@unpack:
        lda (lvl_ptr),y
        sta t3
        tya
        asl
        tax
        lda t3
        and #$0F
        jsr store_cell
        inx
        lda t3
        lsr
        lsr
        lsr
        lsr
        jsr store_cell
        iny
        cpy #8
        bne @unpack
        clc
        lda lvl_ptr
        adc #8
        sta lvl_ptr
        bcc :+
        inc lvl_ptr+1
:       inc emitted
        ; progress bar
        lda prog_acc
        clc
        adc #16
        sta prog_acc
@pr:    lda prog_acc
        cmp rows_total
        bcc @draw
        sbc rows_total
        sta prog_acc
        inc prog_cells
        jsr hud_progress
        bra @pr
@empty: ldy #FIELD_W-1
        lda #0
@e:     sta (gp),y
        dey
        bpl @e
@draw:  jsr draw_row
        ldx cp
        lda next_row,x
        sta cp
        jsr draw_row
        rts
; Stores A into cell X of the grid row at gp, counting blocks. Keeps X, Y.
store_cell:
        phy
        pha
        txa
        tay
        pla
        sta (gp),y
        beq :+
        inc blocks
        bne :+
        inc blocks+1
:       ply
        rts

; ---------------------------------------------------------------------------
; The main game loop
; ---------------------------------------------------------------------------
game_loop:
        jsr next_frame
        lda padnew
        and #CL_PAD_START
        beq @np
        jsr toggle_pause
@np:    lda paused
        bne game_loop
        lda dead
        beq :+
        jmp death_tick
:       jsr update_scroll
        jsr update_ship
        jsr update_bullets
        jsr update_clears
        jsr update_parts
        jsr check_danger
        lda dead
        bne game_loop
        jsr draw_ship_sprites
        jsr update_aim
        jsr check_stage_clear
        bra game_loop

toggle_pause:
        lda paused
        eor #1
        sta paused
        beq @off
        jsr msg_box
        lda #<txt_paused
        sta sptr
        lda #>txt_paused
        sta sptr+1
        ldx #8
        ldy #11
        lda #0
        jmp print
@off:   jmp msg_clear

; Scroll the formation down; emit a row whenever a new row comes into view.
update_scroll:
        lda speed
        sta t0
        lda speed+1
        sta t1
        stz rushing
        lda pad
        and #CL_PAD_B | CL_PAD_UP
        beq @norush
        lda warn
        bne @norush
        inc rushing
        clc
        lda t0
        adc #<RUSH_SPEED
        sta t0
        lda t1
        adc #>RUSH_SPEED
        sta t1
@norush:
        sec
        lda scroll_f
        sbc t0
        sta scroll_f
        lda scroll_y
        sbc t1
        sta scroll_y
        lda scroll_y+1
        sbc #0
        sta scroll_y+1
        bpl @ok
        clc
        lda scroll_y
        adc #<400
        sta scroll_y
        lda scroll_y+1
        adc #>400
        sta scroll_y+1
@ok:    SetScroll #0, scroll_y
        ; top row = scroll_y / 8
        lda scroll_y+1
        sta t1
        lda scroll_y
        lsr t1
        ror
        lsr t1
        ror
        lsr t1
        ror
        cmp top_row
        beq @x
        sta top_row
        tax
        lda prev_row,x
        jsr emit_row
        lda rushing
        beq @x
        lda #RUSH_POINTS
        sta pts
        stz pts+1
        jsr add_points
@x:     rts

; ---------------------------------------------------------------------------
; Ship
; ---------------------------------------------------------------------------
update_ship:
        ; auto-repeat timer runs every frame
        lda move_cd
        beq :+
        dec move_cd
:       lda ship_x
        cmp ship_tx
        bne @move
        ; a fresh press moves at once; holding repeats after a delay
        lda padnew
        and #(CL_PAD_LEFT | CL_PAD_RIGHT)
        beq @held
        lda #MOVE_DELAY
        sta move_cd
        bra @dir
@held:  lda pad
        and #(CL_PAD_LEFT | CL_PAD_RIGHT)
        beq @fire
        lda move_cd
        bne @fire
        lda #MOVE_RATE
        sta move_cd
@dir:   lda pad
        and #CL_PAD_LEFT
        beq @r
        lda ship_col
        beq @r
        dec ship_col
        sec
        lda ship_tx
        sbc #8
        sta ship_tx
        bra @move
@r:     lda pad
        and #CL_PAD_RIGHT
        beq @fire
        lda ship_col
        cmp #FIELD_W-1
        bcs @fire
        inc ship_col
        clc
        lda ship_tx
        adc #8
        sta ship_tx
@move:  lda ship_x
        cmp ship_tx
        beq @fire
        bcc @right
        sec
        sbc #SHIP_STEP
        sta ship_x
        bra @fire
@right: clc
        adc #SHIP_STEP
        sta ship_x
@fire:  lda fire_cd
        beq :+
        dec fire_cd
:       lda pad
        and #CL_PAD_A
        beq @x
        lda padnew
        and #CL_PAD_A
        bne @try
        lda fire_cd
        bne @x
@try:   ; find a free bullet
        ldx #0
@f:     lda b_on,x
        beq @spawn
        inx
        cpx #MAX_BULLETS
        bne @f
@x:     rts
@spawn: lda #1
        sta b_on,x
        ; column under the nose
        lda ship_x
        sec
        sbc #FIELD_X-4
        lsr
        lsr
        lsr
        sta b_col,x
        lda #SHIP_Y-8
        sta b_y,x
        lda #FIRE_DELAY
        sta fire_cd
        lda #SFX_N_SHOOT
        jmp sfx_play

draw_ship_sprites:
        lda ship_x
        sec
        sbc #8
        sta t0
        stz t1
        lda #SHIP_Y
        sta t2
        lda #11
        sta t3
        ldx #SPR_SHIP
        lda #0
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda #1
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda #2
        jsr set_sprite
        lda #SHIP_Y+8
        sta t2
        lda ship_x
        sec
        sbc #8
        sta t0
        inx
        lda #3
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda #4
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda #5
        jmp set_sprite

; ---------------------------------------------------------------------------
; Plane row containing screen pixel A (0-255): A = row.
; ---------------------------------------------------------------------------
screen_to_row:
        clc
        adc scroll_y
        sta t0
        lda scroll_y+1
        adc #0
        sta t1
        ; if >= 400 subtract 400
        lda t1
        cmp #>400
        bcc @div
        bne @sub
        lda t0
        cmp #<400
        bcc @div
@sub:   sec
        lda t0
        sbc #<400
        sta t0
        lda t1
        sbc #>400
        sta t1
@div:   lda t0
        lsr t1
        ror
        lsr t1
        ror
        lsr t1
        ror
        rts

; Screen y of plane row A: t0/t1 = row*8 - scroll_y (mod 400), 16-bit.
row_to_screen:
        tax
        sec
        lda row_pix_lo,x
        sbc scroll_y
        sta t0
        lda row_pix_hi,x
        sbc scroll_y+1
        sta t1
        bpl @x
        clc
        lda t0
        adc #<400
        sta t0
        lda t1
        adc #>400
        sta t1
@x:     rts

; ---------------------------------------------------------------------------
; Bullets
; ---------------------------------------------------------------------------
update_bullets:
        ldx #0
@b:     lda b_on,x
        bne :+
        jmp @next
:       stx t5
        lda b_y,x
        sec
        sbc #BULLET_SPEED
        bcc @kill
        sta b_y,x
        ; cell under the bullet's top pixel
        jsr screen_to_row
        sta cp
        ldx t5
        lda b_col,x
        sta cc
        jsr row_ptr
        ldy cc
        lda (gp),y
        beq @spr
        bmi @spr
        ; hit: stick in the cell below
        and #7
        sta t4
        ldx cp
        lda next_row,x
        sta cp
        jsr row_ptr
        ldy cc
        lda (gp),y
        bne @killx
        lda t4
        sta (gp),y
        inc blocks
        bne :+
        inc blocks+1
:       jsr draw_around
        lda #SFX_N_STICK
        jsr sfx_play
        jsr check_rect
@killx: ldx t5
@kill:  stz b_on,x
        lda #0
        sta spr_on+SPR_BULLETS,x
        bra @next
@spr:   ldx t5
        lda b_col,x
        asl
        asl
        asl
        clc
        adc #FIELD_X
        sta t0
        stz t1
        lda b_y,x
        sta t2
        lda #12
        sta t3
        lda frame
        and #2
        lsr
        clc
        adc #8
        pha
        txa
        clc
        adc #SPR_BULLETS
        tax
        pla
        jsr set_sprite
        ldx t5
@next:  inx
        cpx #MAX_BULLETS
        beq :+
        jmp @b
:       rts

; ---------------------------------------------------------------------------
; Aim marker: where a shot fired now would stick.
; ---------------------------------------------------------------------------
update_aim:
        lda #SHIP_Y
        jsr screen_to_row
        sta cp
        lda ship_x
        sec
        sbc #FIELD_X-4
        lsr
        lsr
        lsr
        sta cc
        ldx #26
@up:    phx
        ldx cp
        lda prev_row,x
        sta cp
        jsr row_ptr
        ldy cc
        lda (gp),y
        sta t3
        plx
        lda t3
        beq @n
        bpl @found
@n:     dex
        bne @up
        stz spr_on+SPR_AIM
        rts
@found: ldx cp
        lda next_row,x
        jsr row_to_screen
        lda t1
        bne @hide
        lda t0
        cmp #SHIP_Y
        bcs @hide
        sta t2
        lda cc
        asl
        asl
        asl
        clc
        adc #FIELD_X
        sta t0
        stz t1
        lda #12
        sta t3
        ldx #SPR_AIM
        lda #10
        jmp set_sprite
@hide:  stz spr_on+SPR_AIM
        rts

; ---------------------------------------------------------------------------
; Rectangle detection from cell (cp, cc): flood fill the 4-connected group.
; ---------------------------------------------------------------------------
check_rect:
        ; base row: the row just above the screen
        ldx top_row
        lda prev_row,x
        sta f_base
        lda cp
        sta qrow
        lda cc
        sta qcol
        jsr row_ptr
        ldy cc
        lda (gp),y
        ora #$40
        sta (gp),y
        lda #1
        sta fq_n
        stz fq_h
        stz f_over
        lda #$FF
        sta f_minv
        sta f_minc
        stz f_maxv
        stz f_maxc
@loop:  ldx fq_h
        cpx fq_n
        bne :+
        jmp @done
:       lda qrow,x
        sta cp
        lda qcol,x
        sta cc
        inc fq_h
        ; relative row
        lda cp
        sec
        sbc f_base
        bcs :+
        adc #PLANE_ROWS
:       cmp f_minv
        bcs :+
        sta f_minv
:       cmp f_maxv
        bcc :+
        sta f_maxv
:       lda cc
        cmp f_minc
        bcs :+
        sta f_minc
:       cmp f_maxc
        bcc :+
        sta f_maxc
:       ; neighbors
        lda cp
        pha
        tax
        lda prev_row,x
        sta cp
        jsr try_cell
        pla
        pha
        tax
        lda next_row,x
        sta cp
        jsr try_cell
        pla
        sta cp
        lda cc
        beq :+
        dec cc
        jsr try_cell
        inc cc
:       lda cc
        cmp #FIELD_W-1
        beq :+
        inc cc
        jsr try_cell
        dec cc
:       jmp @loop
@done:  ; unmark
        ldx #0
@um:    phx
        lda qrow,x
        sta cp
        lda qcol,x
        tay
        jsr row_ptr_keep_y
        lda (gp),y
        and #$BF
        sta (gp),y
        plx
        inx
        cpx fq_n
        bne @um
        lda f_over
        bne @no
        lda f_maxc
        sec
        sbc f_minc
        inc a
        sta rect_w
        cmp #2
        bcc @no
        lda f_maxv
        sec
        sbc f_minv
        inc a
        sta rect_h
        cmp #2
        bcc @no
        ; area = w*h
        stz area
        stz area+1
        ldx rect_h
@m:     clc
        lda area
        adc rect_w
        sta area
        bcc :+
        inc area+1
:       dex
        bne @m
        lda area+1
        bne @no
        lda area
        cmp fq_n
        bne @no
        jmp start_clear
@no:    rts

row_ptr_keep_y:
        ldx cp
        lda grow_lo,x
        sta gp
        lda grow_hi,x
        sta gp+1
        rts

; Adds (cp, cc) to the queue when it is a block not yet visited.
try_cell:
        jsr row_ptr
        ldy cc
        lda (gp),y
        beq @x
        and #$C0
        bne @x
        lda (gp),y
        ora #$40
        sta (gp),y
        ldx fq_n
        cpx #250
        bcc :+
        lda #1
        sta f_over
        rts
:       lda cp
        sta qrow,x
        lda cc
        sta qcol,x
        inc fq_n
@x:     rts

; Starts clearing the rectangle found by check_rect.
start_clear:
        ldx #0
@s:     lda c_timer,x
        beq @got
        inx
        cpx #MAX_CLEARS
        bne @s
        ; all busy: finish slot 0 now
        ldx #0
        phx
        jsr finish_clear
        plx
@got:   lda #CLEAR_TIME
        sta c_timer,x
        lda f_base
        clc
        adc f_minv
        cmp #PLANE_ROWS
        bcc :+
        sbc #PLANE_ROWS
:       sta c_top,x
        lda rect_h
        sta c_h,x
        lda f_minc
        sta c_c0,x
        lda rect_w
        sta c_w,x
        ; mark the cells as clearing
        stx t5
        lda #$80
        sta t3
        jsr rect_or
        lda #32
        sta flash_tile
        ldx t5
        jsr draw_rect
        ; score: area * 10, doubled from 16 cells, tripled from 30
        lda area
        sta pts
        stz pts+1
        ldx #10
        stz t0
        stz t1
@mul:   clc
        lda t0
        adc pts
        sta t0
        lda t1
        adc #0
        sta t1
        dex
        bne @mul
        lda t0
        sta pts
        lda t1
        sta pts+1
        lda area
        cmp #16
        bcc @nob
        asl pts
        rol pts+1
@nob:   lda area
        cmp #30
        bcc @nob2
        clc
        lda pts
        adc t0
        sta pts
        lda pts+1
        adc t1
        sta pts+1
@nob2:  jsr hud_last_rect
        jsr add_points
        ; sparkles at the rectangle's centre
        ldx t5
        lda c_c0,x
        asl
        asl
        asl
        clc
        adc #FIELD_X
        sta t2
        lda c_w,x
        asl
        asl
        clc
        adc t2
        sta t2                  ; centre x
        lda c_top,x
        jsr row_to_screen
        ldx t5
        lda c_h,x
        asl
        asl
        clc
        adc t0
        sta t3                  ; centre y
        jsr spawn_sparkles
        lda #SFX_N_CLEAR
        jmp sfx_play

; ORs t3 into every cell of clear slot X (t5). Uses cp/cc.
rect_or:
        lda c_top,x
        sta cp
        lda c_h,x
        sta t4
@r:     jsr row_ptr
        ldx t5
        lda c_c0,x
        tay
        lda c_w,x
        tax
@c:     lda (gp),y
        ora t3
        sta (gp),y
        iny
        dex
        bne @c
        ldx cp
        lda next_row,x
        sta cp
        dec t4
        bne @r
        ldx t5
        rts

; Draws every cell of clear slot X (t5), optionally with a 1-cell border when
; t2 is nonzero.
draw_rect:
        stz t2
draw_rect_b:
        lda c_top,x
        sta cp
        lda c_h,x
        sta t4
        lda c_c0,x
        sta t0
        lda c_w,x
        sta t1
        lda t2
        beq @go
        ldy cp
        lda prev_row,y
        sta cp
        inc t4
        inc t4
        inc t1
        lda t0
        beq :+
        dec t0
        inc t1
:       lda t0
        clc
        adc t1
        cmp #FIELD_W+1
        bcc @go
        dec t1
@go:
@r:     lda t0
        sta cc
        lda t1
        sta t3
@c:     lda t0
        pha
        lda t1
        pha
        lda t3
        pha
        lda t4
        pha
        jsr draw_cell
        pla
        sta t4
        pla
        sta t3
        pla
        sta t1
        pla
        sta t0
        inc cc
        dec t3
        bne @c
        ldx cp
        lda next_row,x
        sta cp
        dec t4
        bne @r
        ldx t5
        rts

update_clears:
        ldx #0
@s:     lda c_timer,x
        beq @n
        dec c_timer,x
        stx t5
        beq @fin
        lda c_timer,x
        cmp #18
        beq @f1
        cmp #12
        beq @f2
        cmp #6
        beq @f3
        bra @n2
@f1:    lda #33
        bra @fd
@f2:    lda #34
        bra @fd
@f3:    lda #35
@fd:    sta flash_tile
        jsr draw_rect
        bra @n2
@fin:   jsr finish_clear
@n2:    ldx t5
@n:     inx
        cpx #MAX_CLEARS
        bne @s
        rts

; Removes the cells of clear slot X (t5 = X) and redraws around them.
finish_clear:
        stx t5
        stz c_timer,x
        lda c_top,x
        sta cp
        lda c_h,x
        sta t4
@r:     jsr row_ptr
        ldx t5
        lda c_c0,x
        tay
        lda c_w,x
        tax
@c:     lda #0
        sta (gp),y
        sec
        lda blocks
        sbc #1
        sta blocks
        bcs :+
        dec blocks+1
:       iny
        dex
        bne @c
        ldx cp
        lda next_row,x
        sta cp
        dec t4
        bne @r
        ldx t5
        lda #1
        sta t2
        jsr draw_rect_b
        ldx t5
        rts

; ---------------------------------------------------------------------------
; Particles (sparkles). t2 = x, t3 = y of the burst.
; ---------------------------------------------------------------------------
spawn_sparkles:
        ldy #0
        ldx #0
@p:     lda p_life,x
        bne @n
        lda t2
        sta p_x,x
        lda t3
        sta p_y,x
        lda spark_dx,y
        sta p_dx,x
        lda spark_dy,y
        sta p_dy,x
        lda spark_tile,y
        sta p_tile,x
        lda #12
        sta p_pal,x
        lda #24
        sta p_life,x
        iny
        cpy #8
        beq @x
@n:     inx
        cpx #MAX_PARTS
        bne @p
@x:     rts

update_parts:
        ldx #0
@p:     lda p_life,x
        beq @off
        dec p_life,x
        beq @off
        clc
        lda p_x,x
        adc p_dx,x
        sta p_x,x
        clc
        lda p_y,x
        adc p_dy,x
        sta p_y,x
        cmp #200
        bcs @kill
        stx t5
        lda p_x,x
        sta t0
        stz t1
        lda p_y,x
        sta t2
        lda p_pal,x
        sta t3
        lda p_life,x
        and #4
        beq :+
        lda #15
        bra :++
:       lda p_tile,x
:       pha
        txa
        clc
        adc #SPR_PARTS
        tax
        pla
        jsr set_sprite
        ldx t5
        bra @n
@kill:  stz p_life,x
@off:   stz spr_on+SPR_PARTS,x
@n:     inx
        cpx #MAX_PARTS
        bne @p
        rts

; ---------------------------------------------------------------------------
; Danger: a block on the ship's row destroys the ship.
; ---------------------------------------------------------------------------
check_danger:
        lda #SHIP_Y
        jsr row_has_block
        bcc @warn
        ; the ship is hit
        lda #DEATH_TIME
        sta dead
        lda #SFX_N_EXPLODE
        jsr sfx_play
        ldx #SPR_SHIP
@h:     stz spr_on,x
        inx
        cpx #SPR_SHIP+6
        bne @h
        stz spr_on+SPR_AIM
        rts
@warn:  lda #WARN_Y
        jsr row_has_block
        lda #0
        rol
        cmp warn
        beq @same
        sta warn
        jsr hud_warn
@same:  lda warn
        beq @x
        lda frame
        and #7
        bne :+
        jsr hud_warn
:       dec warn_timer
        bpl @x
        lda #90
        sta warn_timer
        lda #SFX_N_WARN
        jmp sfx_play
@x:     rts

; C set when the plane row at screen pixel A holds a (non-clearing) block.
row_has_block:
        jsr screen_to_row
        sta cp
        jsr row_ptr
        ldy #FIELD_W-1
@c:     lda (gp),y
        beq @n
        bpl @yes
@n:     dey
        bpl @c
        clc
        rts
@yes:   sec
        rts

; Ship explosion, then a retry or game over.
death_tick:
        dec dead
        lda dead
        cmp #DEATH_TIME-32
        bcc @done_anim
        ; explosion frame = (DEATH_TIME - dead) / 6
        lda #DEATH_TIME
        sec
        sbc dead
        lsr
        lsr
        lsr
        and #3
        asl
        asl
        clc
        adc #16
        sta t4                  ; first tile of the frame
        lda ship_x
        sec
        sbc #4
        sta t0
        stz t1
        lda #SHIP_Y
        sta t2
        lda #12
        sta t3
        ldx #SPR_BOOM
        lda t4
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda t4
        inc a
        jsr set_sprite
        lda #SHIP_Y+8
        sta t2
        lda ship_x
        sec
        sbc #4
        sta t0
        inx
        lda t4
        clc
        adc #2
        jsr set_sprite
        lda t0
        clc
        adc #8
        sta t0
        inx
        lda t4
        clc
        adc #3
        jsr set_sprite
        jmp game_loop
@done_anim:
        ldx #SPR_BOOM
@h:     stz spr_on,x
        inx
        cpx #SPR_BOOM+4
        bne @h
        lda dead
        beq :+
        jmp game_loop
:       dec lives
        bne @retry
        jmp game_over
@retry: jmp start_stage

; ---------------------------------------------------------------------------
; Stage clear when the whole formation has entered and no block is left.
; ---------------------------------------------------------------------------
check_stage_clear:
        lda emitted
        cmp rows_total
        bcc @x
        lda blocks
        ora blocks+1
        bne @x
        ldx #MAX_CLEARS-1
@c:     lda c_timer,x
        bne @x
        dex
        bpl @c
        jmp stage_clear
@x:     rts

stage_clear:
        pla                     ; drop the return to game_loop
        pla
        ldx #MAX_BULLETS-1
@b:     stz b_on,x
        stz spr_on+SPR_BULLETS,x
        dex
        bpl @b
        stz spr_on+SPR_AIM
        lda #SONG_N_CLEAR
        jsr play_song
        jsr msg_box
        lda #<txt_clear
        sta sptr
        lda #>txt_clear
        sta sptr+1
        ldx #6
        ldy #10
        lda #0
        jsr print
        ; bonus = 1000 * stage number (BCD)
        lda stage
        inc a
        sta pts
        stz pts+1
        jsr bin_to_bcd
        ; bcd (stage number) -> thousands: score += bcd << 12
        lda bcd
        asl
        asl
        asl
        asl
        sta t0
        lda bcd
        lsr
        lsr
        lsr
        lsr
        sta t1
        sed
        clc
        lda score+1
        adc t0
        sta score+1
        lda score+2
        adc t1
        sta score+2
        lda score+3
        adc #0
        sta score+3
        cld
        lda #<txt_bonus
        sta sptr
        lda #>txt_bonus
        sta sptr+1
        ldx #6
        ldy #12
        lda #2
        jsr print
        lda stage
        inc a
        stz t4
        ldx #12
        ldy #12
        jsr print_2d
        lda #<txt_000
        sta sptr
        lda #>txt_000
        sta sptr+1
        ldx #14
        ldy #12
        lda #0
        jsr print
        jsr hud_score
        ; extra ship every stage clear, up to 9
        lda lives
        cmp #9
        bcs :+
        inc lives
        jsr hud_lives
:       lda #180
        jsr wait_frames
        inc stage
        lda stage
        cmp #LEVEL_COUNT
        bcs :+
        jmp start_stage
:       jmp ending

; ---------------------------------------------------------------------------
; Game over
; ---------------------------------------------------------------------------
game_over:
        lda #SONG_N_OVER
        jsr play_song
        jsr msg_box
        lda #<txt_over
        sta sptr
        lda #>txt_over
        sta sptr+1
        ldx #7
        ldy #11
        lda #0
        jsr print
        jsr update_hiscore
        lda #60
        jsr wait_frames
        lda #0
        sta timer
@w:     jsr next_frame
        lda padnew
        and #CL_PAD_START | CL_PAD_A
        bne @x
        dec timer
        bne @w
@x:     jmp title_screen

update_hiscore:
        ldx #3
@c:     lda score,x
        cmp hiscore,x
        bcc @x
        bne @new
        dex
        bpl @c
        rts
@new:   ldx #3
@cp:    lda score,x
        sta hiscore,x
        dex
        bpl @cp
@x:     rts

; ---------------------------------------------------------------------------
; Ending
; ---------------------------------------------------------------------------
ending:
        jsr update_hiscore
        SetLayers #0
        jsr hide_all_sprites
        jsr flush_sprites
        SetViewport #2, #0
        SetChrBanks #3, #3, #0, #1, #4
        DrawScreen BG_STARS, #0, #0, #0
        DrawScreen BG_STARS, #0, #25, #2
        ShowOverlay OVL_ENDING
        lda #<score
        sta ptr
        lda #>score
        sta ptr+1
        ldx #15
        ldy #17
        lda #0
        jsr print_bcd4
        lda #MIA_VIDEO_LAYER_BACKGROUND | MIA_VIDEO_LAYER_OVERLAY | MIA_VIDEO_LAYER_SPRITES
        sta t0
        SetLayers t0
        lda #SONG_N_ENDING
        jsr play_song
        stz title_scroll
        stz title_scroll+1
@loop:  jsr next_frame
        sec
        lda title_scroll
        sbc #1
        sta title_scroll
        lda title_scroll+1
        sbc #0
        sta title_scroll+1
        bpl :+
        lda #<399
        sta title_scroll
        lda #>399
        sta title_scroll+1
:       SetScroll #0, title_scroll
        ; fireworks
        lda frame
        and #15
        bne :+
        jsr random
        and #$7F
        clc
        adc #90
        sta t2
        jsr random
        and #$3F
        clc
        adc #60
        sta t3
        jsr spawn_sparkles
:       jsr update_parts
        lda padnew
        and #CL_PAD_START
        beq @loop
        jmp title_screen

; ---------------------------------------------------------------------------
; Score (BCD)
; ---------------------------------------------------------------------------
; pts (binary 16-bit) -> bcd (3 bytes)
bin_to_bcd:
        stz bcd
        stz bcd+1
        stz bcd+2
        lda pts
        sta t0
        lda pts+1
        sta t1
        ldx #16
        sed
@b:     asl t0
        rol t1
        lda bcd
        adc bcd
        sta bcd
        lda bcd+1
        adc bcd+1
        sta bcd+1
        lda bcd+2
        adc bcd+2
        sta bcd+2
        dex
        bne @b
        cld
        rts

add_points:
        jsr bin_to_bcd
        sed
        clc
        lda score
        adc bcd
        sta score
        lda score+1
        adc bcd+1
        sta score+1
        lda score+2
        adc bcd+2
        sta score+2
        lda score+3
        adc #0
        sta score+3
        cld
        jmp hud_score

; ---------------------------------------------------------------------------
; HUD
; ---------------------------------------------------------------------------
hud_all:
        jsr hud_score
        lda #<hiscore
        sta ptr
        lda #>hiscore
        sta ptr+1
        ldx #23
        ldy #6
        lda #0
        jsr print_bcd4
        lda stage
        inc a
        stz t4
        ldx #23
        ldy #9
        jsr print_2d
        ldx zone
        lda zone_name_lo,x
        sta sptr
        lda zone_name_hi,x
        sta sptr+1
        ldx #23
        ldy #10
        lda #2
        jsr print
        jsr hud_lives
        jsr hud_progress
        lda #<txt_blank16
        sta sptr
        lda #>txt_blank16
        sta sptr+1
        ldx #23
        ldy #19
        lda #0
        jmp print

hud_score:
        lda #<score
        sta ptr
        lda #>score
        sta ptr+1
        ldx #23
        ldy #3
        lda #0
        jmp print_bcd4

hud_lives:
        lda #23
        sta t0
        lda #13
        sta t1
        lda #9
        sta t3
        lda #1
        sta t4
        lda #0
        ldx #0
        jsr ov_fill
        lda lives
        beq @x
        sta t3
        lda #23
        sta t0
        lda #13
        sta t1
        lda #1
        sta t4
        lda #18
        ldx #2
        jmp ov_fill
@x:     rts

hud_progress:
        lda #22
        sta t0
        lda #16
        sta t1
        lda #16
        sta t3
        lda #1
        sta t4
        lda #16
        ldx #2
        jsr ov_fill
        lda prog_cells
        beq @x
        cmp #17
        bcc :+
        lda #16
:       sta t3
        lda #22
        sta t0
        lda #16
        sta t1
        lda #1
        sta t4
        lda #17
        ldx #2
        jmp ov_fill
@x:     rts

; "WxH +points" of the last rectangle
hud_last_rect:
        lda #<txt_blank16
        sta sptr
        lda #>txt_blank16
        sta sptr+1
        ldx #23
        ldy #19
        lda #0
        jsr print
        lda #0
        sta t4
        lda rect_w
        ldx #23
        ldy #19
        jsr print_2d
        lda #<txt_x
        sta sptr
        lda #>txt_x
        sta sptr+1
        ldx #25
        ldy #19
        lda #2
        jsr print
        lda rect_h
        ldx #26
        ldy #19
        jsr print_2d
        ; +points (bcd of pts, 4 digits)
        jsr bin_to_bcd
        lda #'+'
        sta numbuf
        lda bcd+1
        lsr
        lsr
        lsr
        lsr
        ora #'0'
        sta numbuf+1
        lda bcd+1
        and #$0F
        ora #'0'
        sta numbuf+2
        lda bcd
        lsr
        lsr
        lsr
        lsr
        ora #'0'
        sta numbuf+3
        lda bcd
        and #$0F
        ora #'0'
        sta numbuf+4
        stz numbuf+5
        lda #<numbuf
        sta sptr
        lda #>numbuf
        sta sptr+1
        ldx #29
        ldy #19
        lda #0
        jmp print

; Blinks the danger chevrons beside the ship row.
hud_warn:
        lda warn
        beq @off
        lda frame
        and #8
        beq @off
        lda #5
        bra @set
@off:   lda #2
@set:   sta t5
        lda #2
        sta t0
        lda #22
        sta t1
        lda #<OV_AT
        ldx #>OV_AT
        jsr ov_addr
        jsr vw_seek
        lda t5
        sta IDXB_PORT
        lda #19
        sta t0
        lda #<OV_AT
        ldx #>OV_AT
        jsr ov_addr
        jsr vw_seek
        lda t5
        sta IDXB_PORT
        rts

; ===========================================================================
; Data
; ===========================================================================
.segment "RODATA"

song_play_tab: .word ps_title, ps_stage1, ps_stage2, ps_stage3, ps_clear, ps_over, ps_ending
sfx_play_tab:  .word sp_shoot, sp_stick, sp_clear, sp_explode, sp_start, sp_move, sp_warn

zone_chr:      .byte 2, 5, 6
zone_fieldpal: .byte 10, 13, 14
zone_song:     .byte SONG_N_STAGE1, SONG_N_STAGE2, SONG_N_STAGE3
zone_name_lo:  .byte <zn0, <zn1, <zn2
zone_name_hi:  .byte >zn0, >zn1, >zn2
zn0: .byte "NEBULA ZONE ", 0
zn1: .byte "CRYSTAL ZONE", 0
zn2: .byte "QUARK CORE  ", 0

txt_stage:   .byte "STAGE", 0
txt_ready:   .byte "   READY!   ", 0
txt_paused:  .byte "PAUSED", 0
txt_clear:   .byte "STAGE CLEAR!", 0
txt_bonus:   .byte "BONUS", 0
txt_000:     .byte "000", 0
txt_over:    .byte "GAME OVER", 0
txt_x:       .byte "X", 0
txt_blank16: .byte "                ", 0

logo_pal:  .byte 3, 4, 5, 6, 7, 8, 9, 3, 4
orb_off:   .byte 0, 85, 170
orb_pal:   .byte 3, 6, 8

spark_dx:   .byte 2, <-2, 0, 0, 1, <-1, 1, <-1
spark_dy:   .byte 0, 0, 2, <-2, 1, 1, <-1, <-1
spark_tile: .byte 12, 12, 13, 13, 14, 14, 12, 13

; plane row helpers
prev_row:
.repeat PLANE_ROWS, I
  .byte (I + PLANE_ROWS - 1) .mod PLANE_ROWS
.endrepeat
next_row:
.repeat PLANE_ROWS, I
  .byte (I + 1) .mod PLANE_ROWS
.endrepeat
grow_lo:
.repeat PLANE_ROWS, I
  .byte <(grid + I * FIELD_W)
.endrepeat
grow_hi:
.repeat PLANE_ROWS, I
  .byte >(grid + I * FIELD_W)
.endrepeat
nt_row_lo:
.repeat PLANE_ROWS, I
  .byte <(BG_NT + ((I - (I / 25) * 25) * 40 + (I / 25) * 2000 + FIELD_COL))
.endrepeat
nt_row_hi:
.repeat PLANE_ROWS, I
  .byte >(BG_NT + ((I - (I / 25) * 25) * 40 + (I / 25) * 2000 + FIELD_COL))
.endrepeat
at_row_lo:
.repeat PLANE_ROWS, I
  .byte <(BG_AT + ((I - (I / 25) * 25) * 40 + (I / 25) * 2000 + FIELD_COL))
.endrepeat
at_row_hi:
.repeat PLANE_ROWS, I
  .byte >(BG_AT + ((I - (I / 25) * 25) * 40 + (I / 25) * 2000 + FIELD_COL))
.endrepeat
row_pix_lo:
.repeat PLANE_ROWS, I
  .byte <(I * 8)
.endrepeat
row_pix_hi:
.repeat PLANE_ROWS, I
  .byte >(I * 8)
.endrepeat
ov_row_lo:
.repeat 25, I
  .byte <(I * 40)
.endrepeat
ov_row_hi:
.repeat 25, I
  .byte >(I * 40)
.endrepeat
tab_off_lo: .byte <0, 0, <2000
tab_off_hi: .byte >0, 0, >2000

; Background variant per cell: mostly plain, some stars.
star_tab:
.repeat 256, I
  .if ((I * 73 + 41) .mod 256) < 200
    .byte 0
  .elseif ((I * 73 + 41) .mod 256) < 228
    .byte 1
  .elseif ((I * 73 + 41) .mod 256) < 246
    .byte 2
  .else
    .byte 3
  .endif
.endrepeat

sin_tab:
.include "sintab.inc"
