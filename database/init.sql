-- =====================================================================
-- Esports Matchmaking & Tournament Bracket Engine
-- MySQL Initialization Script
-- =====================================================================

DROP DATABASE IF EXISTS esports_db;
-- utf = Unicode Transformation Format. since superchat can have emojies or any native language so to allow user to give support in there comfortable language 
-- we change the encoding from standard and old sql's utf 
CREATE DATABASE esports_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE esports_db;

-- ---------------------------------------------------------------------
-- Table: users
-- ---------------------------------------------------------------------
CREATE TABLE users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    email         VARCHAR(120) NOT NULL UNIQUE,
    elo_rating    INT NOT NULL DEFAULT 1200,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Table: tournaments
-- ---------------------------------------------------------------------
CREATE TABLE tournaments (
    tournament_id INT AUTO_INCREMENT PRIMARY KEY,
    title         VARCHAR(150) NOT NULL,
    format        ENUM('single_elimination', 'double_elimination') NOT NULL DEFAULT 'single_elimination',
    status        ENUM('pending', 'ongoing', 'completed') NOT NULL DEFAULT 'pending',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Table: matches
-- ---------------------------------------------------------------------
CREATE TABLE matches (
    match_id      INT AUTO_INCREMENT PRIMARY KEY,
    tournament_id INT NOT NULL,
    round_number  INT NOT NULL,
    bracket_type  ENUM('winners', 'losers', 'grand_final') NOT NULL DEFAULT 'winners',
    player1_id    INT NULL,
    player2_id    INT NULL,
    winner_id     INT NULL,
    status        ENUM('scheduled', 'in_progress', 'completed') NOT NULL DEFAULT 'scheduled',
    scheduled_at  TIMESTAMP NULL,
    completed_at  TIMESTAMP NULL,
    CONSTRAINT fk_match_tournament FOREIGN KEY (tournament_id) REFERENCES tournaments(tournament_id) ON DELETE CASCADE,
    CONSTRAINT fk_match_player1 FOREIGN KEY (player1_id) REFERENCES users(user_id) ON DELETE SET NULL,
    CONSTRAINT fk_match_player2 FOREIGN KEY (player2_id) REFERENCES users(user_id) ON DELETE SET NULL,
    CONSTRAINT fk_match_winner  FOREIGN KEY (winner_id)  REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE INDEX idx_matches_tournament_round ON matches(tournament_id, round_number);

-- ---------------------------------------------------------------------
-- Table: matchmaking_queue
-- ---------------------------------------------------------------------
CREATE TABLE matchmaking_queue (
    queue_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL,
    status     ENUM('waiting', 'matched', 'cancelled') NOT NULL DEFAULT 'waiting',
    joined_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_queue_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE INDEX idx_queue_status ON matchmaking_queue(status);
CREATE INDEX idx_queue_user_status ON matchmaking_queue(user_id, status);

-- ---------------------------------------------------------------------
-- Table: superchats
-- ---------------------------------------------------------------------
CREATE TABLE superchats (
    superchat_id          INT AUTO_INCREMENT PRIMARY KEY,
    match_id              INT NULL,
    sender_id             INT NULL,
    amount                DECIMAL(10,2) NOT NULL,
    message               VARCHAR(280) NULL,
    payment_status        ENUM('pending', 'completed', 'failed') NOT NULL DEFAULT 'pending',
    transaction_reference VARCHAR(100) NOT NULL UNIQUE,
    created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_superchat_match  FOREIGN KEY (match_id)  REFERENCES matches(match_id) ON DELETE SET NULL,
    CONSTRAINT fk_superchat_sender FOREIGN KEY (sender_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- =====================================================================
-- ELO RECALCULATION TRIGGER
-- Fires when a match transitions to having a winner_id assigned.
-- EA = 1 / (1 + 10^((RB - RA) / 400))
-- RA' = RA + K * (SA - EA)
-- K = 32 (standard for competitive online games)
-- =====================================================================
DELIMITER $$

CREATE TRIGGER trg_matches_after_update_elo
AFTER UPDATE ON matches
FOR EACH ROW
BEGIN
    DECLARE elo_p1 INT;
    DECLARE elo_p2 INT;
    DECLARE expected_p1 DECIMAL(10,6);
    DECLARE expected_p2 DECIMAL(10,6);
    DECLARE score_p1 DECIMAL(3,2);
    DECLARE score_p2 DECIMAL(3,2);
    DECLARE k_factor INT DEFAULT 32;

    -- Only recalculate the first time a winner is recorded on a completed match
    -- with both players present.
    IF NEW.winner_id IS NOT NULL
       AND (OLD.winner_id IS NULL OR OLD.winner_id <> NEW.winner_id)
       AND NEW.player1_id IS NOT NULL
       AND NEW.player2_id IS NOT NULL THEN

        SELECT elo_rating INTO elo_p1 FROM users WHERE user_id = NEW.player1_id;
        SELECT elo_rating INTO elo_p2 FROM users WHERE user_id = NEW.player2_id;

        -- Expected scores
        SET expected_p1 = 1 / (1 + POW(10, (elo_p2 - elo_p1) / 400));
        SET expected_p2 = 1 / (1 + POW(10, (elo_p1 - elo_p2) / 400));

        -- Actual scores (1 = win, 0 = loss)
        IF NEW.winner_id = NEW.player1_id THEN
            SET score_p1 = 1.0;
            SET score_p2 = 0.0;
        ELSE
            SET score_p1 = 0.0;
            SET score_p2 = 1.0;
        END IF;

        UPDATE users
        SET elo_rating = ROUND(elo_p1 + k_factor * (score_p1 - expected_p1))
        WHERE user_id = NEW.player1_id;

        UPDATE users
        SET elo_rating = ROUND(elo_p2 + k_factor * (score_p2 - expected_p2))
        WHERE user_id = NEW.player2_id;

    END IF;
END$$

DELIMITER ;

-- =====================================================================
-- SEED DATA (optional, for quick local testing)
-- =====================================================================
INSERT INTO users (username, email, elo_rating) VALUES
    ('shadowblade', 'shadow@example.com', 1450),
    ('nova_striker', 'nova@example.com',  1500),
    ('frostbyte',    'frost@example.com', 1380),
    ('ember_queen',  'ember@example.com', 1600);

INSERT INTO tournaments (title, format, status) VALUES
    ('Summer Showdown 2026', 'single_elimination', 'ongoing');

INSERT INTO matches (tournament_id, round_number, bracket_type, player1_id, player2_id, status) VALUES
    (1, 1, 'winners', 1, 2, 'scheduled'),
    (1, 1, 'winners', 3, 4, 'scheduled'),
    (1, 2, 'winners', 1, 3, 'scheduled'),
    (1, 2, 'winners', 2, 4, 'scheduled'),
    (1, 3, 'grand_final', 1, 4, 'scheduled');
    
USE esports_db;
-- Match 1 is between Player 1 (shadowblade) and Player 2 (nova_striker)
-- Setting Player 1 as the winner automatically fires the Elo trigger!
UPDATE matches SET winner_id = 1, status = 'completed' WHERE match_id = 1;

USE esports_db;

CREATE TABLE IF NOT EXISTS matchmaking_queue (
    queue_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    status ENUM('waiting', 'matched', 'cancelled') NOT NULL DEFAULT 'waiting',
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_queue_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;