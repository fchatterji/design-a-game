"""API tests: each endpoint of the hangman v1 API through the FastAPI app."""

from hangman.api import API_PREFIX as API


def test_create_user(client):
    response = client.post(f"{API}/user", params={"user_name": "alice", "email": "a@example.com"})
    assert response.status_code == 200
    assert response.json() == {
        "name": "alice",
        "email": "a@example.com",
        "games_played": 0,
        "wins": 0,
        "win_ratio": 0.0,
    }


def test_create_user_twice_conflicts(client, make_user):
    make_user("alice")
    response = client.post(f"{API}/user", params={"user_name": "alice"})
    assert response.status_code == 409
    assert response.json()["detail"] == "A User with that name already exists!"


def test_new_game(make_user, make_game):
    make_user()
    game = make_game()
    assert game["guessed_word"] == "****"
    assert game["attempts_remaining"] == 9
    assert game["game_over"] is False
    assert game["user_name"] == "alice"
    assert game["message"] == "Good luck playing hangman!"
    assert game["history"] == ["Game created"]


def test_new_game_custom_attempts(make_user, make_game):
    make_user()
    assert make_game(attempts=3)["attempts_remaining"] == 3


def test_new_game_unknown_user(client):
    response = client.post(f"{API}/game", json={"user_name": "nobody"})
    assert response.status_code == 404


def test_get_game_and_history(client, make_user, make_game):
    make_user()
    key = make_game()["urlsafe_key"]

    game = client.get(f"{API}/game/{key}").json()
    assert game["urlsafe_key"] == key
    assert game["message"] == ""

    history = client.get(f"{API}/game/history/{key}").json()
    assert history == {"urlsafe_key": key, "history": ["Game created"]}


def test_unknown_and_malformed_game_keys(client, move):
    assert client.get(f"{API}/game/{'0' * 32}").status_code == 404
    assert client.get(f"{API}/game/history/{'0' * 32}").status_code == 404
    assert client.put(f"{API}/game/cancel/{'0' * 32}").status_code == 404
    assert move("0" * 32, "a").status_code == 404
    assert client.get(f"{API}/game/not-a-key").status_code == 400


def test_correct_letter_reveals_every_position(make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    game = move(key, "U").json()
    assert game["guessed_word"] == "*u**"
    assert game["attempts_remaining"] == 9
    assert game["message"] == "play again!"
    assert game["history"][-1] == "Guessed: u, which is True. 9 attempts remaining"


def test_wrong_letter_costs_an_attempt(make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    game = move(key, "z").json()
    assert game["guessed_word"] == "****"
    assert game["attempts_remaining"] == 8
    assert game["history"][-1] == "Guessed: z, which is False. 8 attempts remaining"


def test_invalid_guesses_are_rejected(make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    move(key, "d")

    assert move(key, "").json()["detail"] == "Please enter a letter!"
    assert move(key, "4").json()["detail"] == "Only letters are allowed :)"
    assert move(key, "d").json()["detail"] == "You have already tried this letter :)"
    assert move(key, "D").status_code == 400


def test_win_by_letters_records_score_and_stats(client, make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    move(key, "z")
    for letter in "duc":
        move(key, letter)
    game = move(key, "k").json()

    assert game["game_over"] is True
    assert game["guessed_word"] == "duck"
    assert game["message"] == "You win!"
    assert game["history"][-1] == "Guessed: k, game won. The secret word was duck"

    scores = client.get(f"{API}/scores").json()["items"]
    assert len(scores) == 1
    assert scores[0]["won"] is True
    assert scores[0]["score"] == 10 + 5 * 8

    user = client.get(f"{API}/rankings").json()["items"][0]
    assert (user["wins"], user["games_played"], user["win_ratio"]) == (1, 1, 1.0)


def test_win_by_guessing_the_whole_word(client, make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    game = move(key, "Duck").json()
    assert game["game_over"] is True
    assert game["guessed_word"] == "duck"
    assert game["history"][-1] == "Guessed duck, game won, this was the secret word!"
    assert client.get(f"{API}/scores").json()["items"][0]["score"] == 55


def test_running_out_of_attempts_loses(client, make_user, make_game, move):
    make_user()
    key = make_game(attempts=2)["urlsafe_key"]
    move(key, "x")
    game = move(key, "y").json()

    assert game["game_over"] is True
    assert game["attempts_remaining"] == 0
    assert game["message"] == "No attempts remaining, you lost :("
    assert game["history"][-1] == "Guessed: y, game lost. The secret word was duck"

    score = client.get(f"{API}/scores").json()["items"][0]
    assert (score["won"], score["score"]) == (False, 0)
    user = client.get(f"{API}/rankings").json()["items"][0]
    assert (user["wins"], user["games_played"]) == (0, 1)


def test_moves_on_finished_game_are_forbidden(make_user, make_game, move):
    make_user()
    key = make_game()["urlsafe_key"]
    move(key, "duck")
    response = move(key, "a")
    assert response.status_code == 403
    assert response.json()["detail"] == "Illegal action: Game is already over."


def test_cancel_game(client, make_user, make_game):
    make_user()
    key = make_game()["urlsafe_key"]

    response = client.put(f"{API}/game/cancel/{key}")
    assert response.status_code == 200
    game = response.json()
    assert game["game_over"] is True
    assert game["message"] == "You have canceled the game"
    assert game["history"] == ["Game created", "game cancelled"]

    assert client.put(f"{API}/game/cancel/{key}").status_code == 403
    assert client.get(f"{API}/scores").json()["items"] == []


def test_user_games_lists_only_active_games(client, make_user, make_game):
    make_user()
    active = make_game()["urlsafe_key"]
    cancelled = make_game()["urlsafe_key"]
    client.put(f"{API}/game/cancel/{cancelled}")

    games = client.get(f"{API}/games/user/alice").json()["items"]
    assert [game["urlsafe_key"] for game in games] == [active]
    assert client.get(f"{API}/games/user/nobody").status_code == 404


def test_high_scores_and_user_scores(client, make_user, make_game, move):
    make_user("alice")
    make_user("bob")
    alice_low = make_game("alice")["urlsafe_key"]
    move(alice_low, "x")
    move(alice_low, "duck")
    move(make_game("bob")["urlsafe_key"], "duck")
    alice_lost = make_game("alice", attempts=1)["urlsafe_key"]
    move(alice_lost, "x")

    high = client.get(f"{API}/highscores").json()["items"]
    assert [(s["user_name"], s["score"]) for s in high] == [
        ("bob", 55),
        ("alice", 50),
        ("alice", 0),
    ]

    alice = client.get(f"{API}/scores/user/alice").json()["items"]
    assert [s["score"] for s in alice] == [50, 0]
    assert client.get(f"{API}/scores/user/nobody").status_code == 404


def test_rankings_order_by_wins_then_ratio(client, make_user, make_game, move):
    for name in ("carol", "alice", "bob"):
        make_user(name)
    # alice: 2 wins / 3 games, bob: 2 wins / 2 games, carol: 0 wins / 0 games
    for name, guesses in (
        ("alice", ["duck"]),
        ("alice", ["duck"]),
        ("bob", ["duck"]),
        ("bob", ["duck"]),
    ):
        key = make_game(name)["urlsafe_key"]
        for guess in guesses:
            move(key, guess)
    move(make_game("alice", attempts=1)["urlsafe_key"], "x")

    ranking = client.get(f"{API}/rankings").json()["items"]
    assert [user["name"] for user in ranking] == ["bob", "alice", "carol"]


def test_average_attempts_is_cached_after_new_game(client, make_user, make_game, move):
    assert client.get(f"{API}/games/average_attempts").json() == {"message": ""}

    make_user()
    make_game(attempts=9)
    make_game(attempts=4)
    message = client.get(f"{API}/games/average_attempts").json()["message"]
    assert message == "The average moves remaining is 6.50"


def test_cache_task_endpoint_refreshes_average(client, make_user, make_game, move):
    make_user()
    key = make_game(attempts=5)["urlsafe_key"]
    move(key, "x")

    assert client.post("/tasks/cache_average_attempts").status_code == 204
    message = client.get(f"{API}/games/average_attempts").json()["message"]
    assert message == "The average moves remaining is 4.00"
