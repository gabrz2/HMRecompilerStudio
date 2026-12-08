#include "gcrt/frontend.hpp"

int main(int argc, char** argv) {
    gcrt::GameInfo game{};
    game.title = "Harvest Moon: A Wonderful Life";
    // Initial NTSC EFB-height baseline. Verify against the game's actual render mode on device.
    game.efb_height = 480;
    // No static program is embedded: the frontend reads the user's disc and translates its DOL
    // on first launch, then dynamically translates modules after the game's OSLink calls.
    game.symbols = nullptr;
    game.config = "game-config/game.cfg";
    return gcrt::run_frontend(game, argc, argv);
}
