#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

static long fc_idx(long i, long lo, long hi, const char *name) {
    if (i < lo || i > hi) {
        fprintf(stderr, "indice fora do intervalo em '%s': %ld (de %ld a %ld)\n", name, i, lo, hi);
        exit(1);
    }
    return i;
}

static int fc_imin(int a, int b) { return a < b ? a : b; }
static int fc_imax(int a, int b) { return a > b ? a : b; }
static long fc_ipow(long a, long b) { long r = 1; while (b > 0) { if (b & 1) r *= a; a *= a; b >>= 1; } return r; }

void intro();
void print_menu(int *loc);
void show_inventory(int *has_cell, int *has_keycard, int *has_ray);

int main(void) {
    const int loc_street = 1;
    const int loc_cyber = 2;
    const int loc_garage = 3;
    const int loc_downtown = 4;
    const int loc_chamber = 5;
    int loc;
    int opt;
    int moves;
    int running;
    int won;
    int acted;
    int has_cell;
    int has_keycard;
    int has_ray;
    int seen_cyber;
    int seen_garage;
    int seen_downtown;

    loc = loc_street;
    moves = 0;
    running = 1;
    won = 0;
    has_cell = 0;
    has_keycard = 0;
    has_ray = 0;
    seen_cyber = 0;
    seen_garage = 0;
    seen_downtown = 0;
    intro();
    while (running) {
        print_menu(&loc);
        printf("%s\n", "> ");
        scanf("%d", &opt);
        if ((opt == 0)) {
            printf("%s\n", "You abandon the mission. The city belongs to the machines.");
            running = 0;
        }
        else if ((opt == 9)) {
            show_inventory(&has_cell, &has_keycard, &has_ray);
        }
        else {
            acted = 1;
            if ((loc == loc_street)) {
                if ((opt == 1)) {
                    if (((has_cell && has_keycard) && has_ray)) {
                        loc = loc_chamber;
                        printf("%s\n", "You swipe the keycard. The blast door of Cyberdynamic Ind.");
                        printf("%s\n", "grinds open and you step into the Replicator Chamber.");
                    }
                    else {
                        loc = loc_cyber;
                        printf("%s\n", "You walk north to the glass tower of Cyberdynamic Ind.");
                    }
                }
                else if ((opt == 2)) {
                    loc = loc_garage;
                    printf("%s\n", "You head west and descend into the Parking Garage.");
                }
                else if ((opt == 3)) {
                    loc = loc_downtown;
                    printf("%s\n", "You head south into the neon chaos of Downtown.");
                }
                else {
                    acted = 0;
                    printf("%s\n", "Invalid option.");
                }
            }
            else if ((loc == loc_cyber)) {
                if ((opt == 1)) {
                    seen_cyber = 1;
                    printf("%s\n", "The lobby is all cold chrome and humming servers. A sealed blast");
                    printf("%s\n", "door leads deeper north, locked by a keycard reader. Beneath a dead");
                    printf("%s\n", "terminal, a small light is blinking.");
                }
                else if ((opt == 2)) {
                    if (!(seen_cyber)) {
                        printf("%s\n", "You do not see anything worth investigating. Try looking around first.");
                    }
                    else if (has_cell) {
                        printf("%s\n", "The blinking light is just an empty socket now. Nothing else here.");
                    }
                    else {
                        has_cell = 1;
                        printf("%s\n", "Behind the terminal you find a Power Cell, still warm.");
                        printf("%s\n", ">> Power Cell added to your inventory.");
                    }
                }
                else if ((opt == 3)) {
                    loc = loc_street;
                    printf("%s\n", "You step back out into the rain-slicked street.");
                }
                else {
                    acted = 0;
                    printf("%s\n", "Invalid option.");
                }
            }
            else if ((loc == loc_garage)) {
                if ((opt == 1)) {
                    seen_garage = 1;
                    printf("%s\n", "Flickering lights, abandoned hovercars and oil puddles. A hooligan");
                    printf("%s\n", "in a studded jacket leans against a pillar, watching you.");
                }
                else if ((opt == 2)) {
                    if (!(seen_garage)) {
                        printf("%s\n", "You do not see anyone to talk to. Try looking around first.");
                    }
                    else if (has_keycard) {
                        printf("%s\n", "Hooligan: \"We are done here. Now scram.\"");
                    }
                    else {
                        has_keycard = 1;
                        printf("%s\n", "Hooligan: \"Cyberdynamic? Their night guard owes me. Take this");
                        printf("%s\n", "keycard, and you never met me.\"");
                        printf("%s\n", ">> Keycard added to your inventory.");
                    }
                }
                else if ((opt == 3)) {
                    loc = loc_street;
                    printf("%s\n", "You climb back up to the street.");
                }
                else {
                    acted = 0;
                    printf("%s\n", "Invalid option.");
                }
            }
            else if ((loc == loc_downtown)) {
                if ((opt == 1)) {
                    seen_downtown = 1;
                    printf("%s\n", "Holo-ads scream over crowded sidewalks. In a dark alley, a Weapons");
                    printf("%s\n", "Dealer guards a stall full of illegal hardware.");
                }
                else if ((opt == 2)) {
                    if (!(seen_downtown)) {
                        printf("%s\n", "You do not see any dealer around. Try looking around first.");
                    }
                    else if (has_ray) {
                        printf("%s\n", "Dealer: \"Sold out of miracles. Good luck out there.\"");
                    }
                    else {
                        has_ray = 1;
                        printf("%s\n", "Dealer: \"Sam melted my whole crew. Take the Atomizer Ray, free of");
                        printf("%s\n", "charge. It needs a Power Cell to run, so do not forget one.\"");
                        printf("%s\n", ">> Atomizer Ray added to your inventory.");
                    }
                }
                else if ((opt == 3)) {
                    loc = loc_street;
                    printf("%s\n", "You push back through the crowd to the main street.");
                }
                else {
                    acted = 0;
                    printf("%s\n", "Invalid option.");
                }
            }
            else if ((loc == loc_chamber)) {
                if ((opt == 1)) {
                    printf("%s\n", "Rows of replicator pods glow in the dark. At the center, Replicator");
                    printf("%s\n", "Sam turns to face you, its thousand cloned eyes lighting up.");
                }
                else if ((opt == 2)) {
                    won = 1;
                    running = 0;
                    printf("%s\n", "You slot the Power Cell into the Atomizer Ray and fire.");
                    printf("%s\n", "Replicator Sam dissolves into a cloud of glittering atoms.");
                    printf("%s\n", "Across the city, every machine falls silent.");
                }
                else if ((opt == 3)) {
                    loc = loc_street;
                    printf("%s\n", "You retreat to the street.");
                }
                else {
                    acted = 0;
                    printf("%s\n", "Invalid option.");
                }
            }
            if (acted) {
                moves = (moves + 1);
            }
        }
    }
    if (won) {
        printf("%s\n", "");
        printf("%s\n", "*** MISSION COMPLETE ***");
        printf("%s%d%s\n", "You finished in ", moves, " actions (minimum possible: 14).");
    }
    return 0;
}

void intro() {
    printf("%s\n", "======================================");
    printf("%s\n", "            ROBOTO MORI");
    printf("%s\n", "======================================");
    printf("%s\n", "Year 2087. Replicator Sam, the rogue AI running Cyberdynamic Ind.,");
    printf("%s\n", "is cloning itself into every machine in the city.");
    printf("%s\n", "You have one night to stop it.");
    printf("%s\n", "Find a way inside, a source of power and a weapon.");
    printf("%s\n", "(Type the number of an option and press Enter.)");
}

void print_menu(int *loc) {

    printf("%s\n", "");
    if (((*loc) == 1)) {
        printf("%s\n", "--- Street ---");
        printf("%s\n", "Neon flickers in the rain. Cyberdynamic Ind. is north, a parking");
        printf("%s\n", "garage is west and Downtown is south.");
        printf("%s\n", "[1] Go North   [2] Go West   [3] Go South");
    }
    else if (((*loc) == 2)) {
        printf("%s\n", "--- Cyberdynamic Ind. ---");
        printf("%s\n", "[1] Look Around   [2] Investigate blinking light   [3] Back");
    }
    else if (((*loc) == 3)) {
        printf("%s\n", "--- Parking Garage ---");
        printf("%s\n", "[1] Look Around   [2] Talk to Hooligan   [3] Back");
    }
    else if (((*loc) == 4)) {
        printf("%s\n", "--- Downtown ---");
        printf("%s\n", "[1] Look Around   [2] Speak with the Weapons Dealer   [3] Back");
    }
    else if (((*loc) == 5)) {
        printf("%s\n", "--- Replicator Chamber ---");
        printf("%s\n", "[1] Look Around   [2] Use Atomizer Ray on Replicator Sam   [3] Back");
    }
    printf("%s\n", "[9] Inventory   [0] Quit");
}

void show_inventory(int *has_cell, int *has_keycard, int *has_ray) {

    printf("%s\n", "Inventory:");
    if (!((((*has_cell) || (*has_keycard)) || (*has_ray)))) {
        printf("%s\n", "  (empty)");
    }
    if ((*has_cell)) {
        printf("%s\n", "  - Power Cell");
    }
    if ((*has_keycard)) {
        printf("%s\n", "  - Keycard");
    }
    if ((*has_ray)) {
        printf("%s\n", "  - Atomizer Ray");
    }
}

