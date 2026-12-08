#include "gcrt/frontend.hpp"

int main(int argc, char** argv) {
    gcrt::GameInfo game{};
    game.title = "Harvest Moon: A Wonderful Life";
    // Initial NTSC EFB-height baseline; validate the game's render mode on the target.
    game.efb_height = 480;
    // Generated locally by gcdiscover from the user's GYWEE9 main.dol.
    // gcbe and the runtime use this same symbol list, so the offline cache is reusable.
    game.symbols = "symbols.txt";
    game.config = "game-config/game.cfg";
    return gcrt::run_frontend(game, argc, argv);
}
