# Swipe

Personalized deck (`SwipeScreen.tsx`) from `POST /cards/deck`. Right = like
(`positive`), left = reject (`negative`), up = pass (`pass`, no preference signal);
buttons offer the same actions. Each swipe goes to `POST /cards/swipe` with a
client-generated `event_id`, so a retry is applied only once. The next deck is
requested once pending swipes are saved, so already-swiped places are left out.

The specification's "must have" (locks the place in the plan) and "later" directions are
not supported by the API yet.
