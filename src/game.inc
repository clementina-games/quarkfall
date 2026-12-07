; Quarkfall constants shared by the sources.
LEVEL_COUNT  = 12       ; stages (tools/gen_levels.py)
PLANE_ROWS   = 50       ; background plane rows (viewport mode 2)
FIELD_W      = 16       ; well width in cells
FIELD_COL    = 3        ; first background column of the well
FIELD_X      = FIELD_COL * 8
SHIP_Y       = 176      ; ship top; a block reaching this line destroys it
WARN_Y       = 152      ; blocks below this line sound the alarm
MAX_BULLETS  = 4
MAX_CLEARS   = 4
MAX_PARTS    = 12
NUM_SPRITES  = 32
SHIP_STEP    = 4        ; pixels per frame while sliding between columns
MOVE_DELAY   = 15       ; frames a direction must be held before it repeats
MOVE_RATE    = 7        ; frames between repeated moves while held
FIRE_DELAY   = 8        ; frames between shots while fire is held
BULLET_SPEED = 5
CLEAR_TIME   = 24       ; frames a completed rectangle flashes
DEATH_TIME   = 90
RUSH_SPEED   = 320      ; extra scroll speed (8.8) while rushing
RUSH_POINTS  = 5        ; points per row rushed

VW_ID        = $21      ; the game's MIA write descriptor (window B)
BG_NT        = $00C200
BG_AT        = $00E140
OV_NT        = $010080
OV_AT        = $010468
OAM_BASE     = $010850
SFX_VOICE    = 3

; sprite records
SPR_SHIP     = 0        ; 6
SPR_AIM      = 6
SPR_BULLETS  = 7        ; MAX_BULLETS
SPR_BOOM     = 11       ; 4
SPR_PARTS    = 15       ; MAX_PARTS
SPR_ORBS     = 27       ; 3
SPR_CURSOR   = 30

; music and effects
SONG_N_TITLE  = 0
SONG_N_STAGE1 = 1
SONG_N_STAGE2 = 2
SONG_N_STAGE3 = 3
SONG_N_CLEAR  = 4
SONG_N_OVER   = 5
SONG_N_ENDING = 6
SFX_N_SHOOT   = 0
SFX_N_STICK   = 1
SFX_N_CLEAR   = 2
SFX_N_EXPLODE = 3
SFX_N_START   = 4
SFX_N_MOVE    = 5
SFX_N_WARN    = 6
