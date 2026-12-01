# =================================================================================================
# Contributing Authors:	    Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Email Addresses:          brenna.lambert@uky.edu, daniel.keetam@uky.edu, dmmc271@uky.edu
# Date:                     11/30/2026
# Purpose:                  Pong client. Connects to the server, sends this player's paddle,
#                           and plays a match against the other client.
# Misc:                     The left player runs the ball and the score. The right player follows
#                           those updates. Messages are split on newlines.
# =================================================================================================

import pygame
import tkinter as tk
import sys
import socket
import threading

from assets.code.helperCode import *


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Read newline-separated updates from the server on a background thread.
# Pre:                      client is a connected TCP socket. shared_state and state_lock exist.
# Post:                     shared_state holds the newest update, or connected is set False
#                           when the server drops the match.
# =================================================================================================
def receive_updates(
    client: socket.socket,
    shared_state: dict[str, object],
    state_lock: threading.Lock,
    initial_buffer: str = ""
) -> None:
    buffer = initial_buffer
    try:
        while True:
            disconnected = False

            # TCP can hand us part of a message, so only use a full line.
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                if line == "DISCONNECT":
                    disconnected = True
                    break

                parts = line.split("|")
                if len(parts) != 10 or parts[0] != "STATE":
                    continue
                try:
                    opp_y = int(float(parts[1]))
                    ball_x = int(float(parts[3]))
                    ball_y = int(float(parts[4]))
                    ball_xvel = int(float(parts[5]))
                    ball_yvel = int(float(parts[6]))
                    l_score = int(parts[7])
                    r_score = int(parts[8])
                except ValueError:
                    continue

                with state_lock:
                    shared_state["opp_y"] = opp_y
                    shared_state["ball_x"] = ball_x
                    shared_state["ball_y"] = ball_y
                    shared_state["ball_xvel"] = ball_xvel
                    shared_state["ball_yvel"] = ball_yvel
                    shared_state["l_score"] = l_score
                    shared_state["r_score"] = r_score
                    shared_state["has_update"] = True

            if disconnected:
                with state_lock:
                    shared_state["connected"] = False
                break

            data = client.recv(1024)
            if not data:
                with state_lock:
                    shared_state["connected"] = False
                break
            buffer += data.decode("utf-8")
    except OSError:
        # The game loop closed the socket, or the other side dropped.
        with state_lock:
            shared_state["connected"] = False
    except Exception as exc:
        print(f"Receive thread stopped: {exc}")
        with state_lock:
            shared_state["connected"] = False


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Run one match. Left updates the ball and score. Right draws what
#                           left sends and only moves their own paddle.
# Pre:                      The server already sent the screen size and which paddle we are.
# Post:                     The pygame window is closed and the client socket is closed.
# =================================================================================================
def playGame(screenWidth:int, screenHeight:int, playerPaddle:str, client:socket.socket, initialBuffer:str="") -> None:

    # Pygame inits
    pygame.mixer.pre_init(44100, -16, 2, 2048)
    pygame.init()

    # Constants
    WHITE = (255,255,255)
    clock = pygame.time.Clock()
    scoreFont = pygame.font.Font("./assets/fonts/pong-score.ttf", 32)
    winFont = pygame.font.Font("./assets/fonts/visitor.ttf", 48)
    pointSound = pygame.mixer.Sound("./assets/sounds/point.wav")
    bounceSound = pygame.mixer.Sound("./assets/sounds/bounce.wav")

    # Display objects
    screen = pygame.display.set_mode((screenWidth, screenHeight))
    winMessage = pygame.Rect(0,0,0,0)
    topWall = pygame.Rect(-10,0,screenWidth+20, 10)
    bottomWall = pygame.Rect(-10, screenHeight-10, screenWidth+20, 10)
    centerLine = []
    for i in range(0, screenHeight, 10):
        centerLine.append(pygame.Rect((screenWidth/2)-5,i,5,5))

    # Paddle properties and init
    paddleHeight = 50
    paddleWidth = 10
    paddleStartPosY = (screenHeight/2)-(paddleHeight/2)
    leftPaddle = Paddle(pygame.Rect(10,paddleStartPosY, paddleWidth, paddleHeight))
    rightPaddle = Paddle(pygame.Rect(screenWidth-20, paddleStartPosY, paddleWidth, paddleHeight))

    ball = Ball(pygame.Rect(screenWidth/2, screenHeight/2, 5, 5), -5, 0)

    if playerPaddle == "left":
        opponentPaddleObj = rightPaddle
        playerPaddleObj = leftPaddle
    else:
        opponentPaddleObj = leftPaddle
        playerPaddleObj = rightPaddle

    lScore = 0
    rScore = 0

    sync = 0
    state_lock = threading.Lock()

    shared_state: dict[str, object] = {
        "opp_y": int(paddleStartPosY),
        "ball_x": int(screenWidth / 2),
        "ball_y": int(screenHeight / 2),
        "ball_xvel": -5,
        "ball_yvel": 0,
        "l_score": 0,
        "r_score": 0,
        "has_update": False,
        "connected": True,
    }

    # Same socket as the game loop. This thread only receives.
    threading.Thread(
        target=receive_updates,
        args=(client, shared_state, state_lock, initialBuffer),
        daemon=True
    ).start()

    while True:
        # Wiping the screen
        screen.fill((0,0,0))

        # Getting keypress events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                try:
                    client.close()
                except OSError:
                    pass
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_DOWN:
                    playerPaddleObj.moving = "down"

                elif event.key == pygame.K_UP:
                    playerPaddleObj.moving = "up"

            elif event.type == pygame.KEYUP:
                playerPaddleObj.moving = ""

        # =========================================================================================
        # Apply the other player's latest update. Right also copies the ball and the score,
        # since left is the one actually running them.
        playPoint = False
        playBounce = False
        with state_lock:
            connected = bool(shared_state["connected"])
            if shared_state["has_update"]:
                opponentPaddleObj.rect.y = int(shared_state["opp_y"])
                if playerPaddle == "right":
                    newXVel = int(shared_state["ball_xvel"])
                    newYVel = int(shared_state["ball_yvel"])
                    newL = int(shared_state["l_score"])
                    newR = int(shared_state["r_score"])
                    if newL != lScore or newR != rScore:
                        playPoint = True
                    elif newXVel != ball.xVel or newYVel != ball.yVel:
                        playBounce = True
                    ball.rect.x = int(shared_state["ball_x"])
                    ball.rect.y = int(shared_state["ball_y"])
                    ball.xVel = newXVel
                    ball.yVel = newYVel
                    lScore = newL
                    rScore = newR
                shared_state["has_update"] = False

        if playPoint:
            pointSound.play()
        elif playBounce:
            bounceSound.play()
        if not connected:
            print("Connection lost.")
            break
        # =========================================================================================

        # Our paddle moves here. The other paddle is placed from the update above.
        if playerPaddleObj.moving == "down":
            if playerPaddleObj.rect.bottomleft[1] < screenHeight-10:
                playerPaddleObj.rect.y += playerPaddleObj.speed
        elif playerPaddleObj.moving == "up":
            if playerPaddleObj.rect.topleft[1] > 10:
                playerPaddleObj.rect.y -= playerPaddleObj.speed

        # If the game is over, display the win message
        if lScore > 4 or rScore > 4:
            winText = "Player 1 Wins! " if lScore > 4 else "Player 2 Wins! "
            textSurface = winFont.render(winText, False, WHITE, (0,0,0))
            textRect = textSurface.get_rect()
            textRect.center = ((screenWidth/2), screenHeight/2)
            winMessage = screen.blit(textSurface, textRect)
        else:

            # ==== Ball Logic =====================================================================
            # Only the left player moves the ball. Right draws the position left sent.
            if playerPaddle == "left":
                ball.updatePos()

                # If the ball makes it past the edge of the screen, update score, etc.
                if ball.rect.x > screenWidth:
                    lScore += 1
                    pointSound.play()
                    ball.reset(nowGoing="left")
                elif ball.rect.x < 0:
                    rScore += 1
                    pointSound.play()
                    ball.reset(nowGoing="right")

                # If the ball hits a paddle, push it back out so it does not hit again next frame.
                if ball.rect.colliderect(leftPaddle.rect):
                    bounceSound.play()
                    ball.hitPaddle(leftPaddle.rect.center[1])
                    ball.rect.left = leftPaddle.rect.right
                elif ball.rect.colliderect(rightPaddle.rect):
                    bounceSound.play()
                    ball.hitPaddle(rightPaddle.rect.center[1])
                    ball.rect.right = rightPaddle.rect.left

                # If the ball hits a wall
                if ball.rect.colliderect(topWall):
                    bounceSound.play()
                    ball.hitWall()
                    ball.rect.top = topWall.bottom
                elif ball.rect.colliderect(bottomWall):
                    bounceSound.play()
                    ball.hitWall()
                    ball.rect.bottom = bottomWall.top

            pygame.draw.rect(screen, WHITE, ball)
            # ==== End Ball Logic =================================================================

        # Drawing the dotted line in the center
        for i in centerLine:
            pygame.draw.rect(screen, WHITE, i)

        # Drawing the player's new location
        for paddle in [playerPaddleObj, opponentPaddleObj]:
            pygame.draw.rect(screen, WHITE, paddle)

        pygame.draw.rect(screen, WHITE, topWall)
        pygame.draw.rect(screen, WHITE, bottomWall)
        scoreRect = updateScore(lScore, rScore, screen, WHITE, scoreFont)
        pygame.display.update()
        clock.tick(60)

        # =========================================================================================
        # Send our paddle plus the ball and score we currently have.
        # Left's copy is the one the other client should follow.
        sync += 1
        state_msg = (
            f"STATE|{playerPaddleObj.rect.y}|{playerPaddleObj.moving}|"
            f"{ball.rect.x}|{ball.rect.y}|{ball.xVel}|{ball.yVel}|"
            f"{lScore}|{rScore}|{sync}\n"
        )
        try:
            client.sendall(state_msg.encode("utf-8"))
        except OSError:
            print("Connection lost.")
            break
        # =========================================================================================

    pygame.quit()
    try:
        client.close()
    except OSError:
        pass


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Connect to the server, read the screen size and paddle side, then
#                           start the match.
# Pre:                      The server is listening on the ip and port from the join screen.
# Post:                     The match has ended and the tk window is closed, or the label shows
#                           why the connection failed.
# =================================================================================================
def joinServer(ip:str, port:str, errorLabel:tk.Label, app:tk.Tk) -> None:
    # Purpose:      This method is fired when the join button is clicked
    # Arguments:
    # ip            A string holding the IP address of the server
    # port          A string holding the port the server is using
    # errorLabel    A tk label widget, modify it's text to display messages to the user (example below)
    # app           The tk window object, needed to kill the window

    # TCP so the updates stay in order.
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Get the required information from your server (screen width, height & player paddle, "left or "right)
    try:
        errorLabel.config(text="Connecting... Waiting for opponent...")
        errorLabel.update()
        client.connect((ip.strip(), int(port.strip())))

        buffer = ""
        while "\n" not in buffer:
            chunk = client.recv(1024)
            if not chunk:
                raise ConnectionError("Server closed before the game started.")
            buffer += chunk.decode("utf-8")

        startLine, remainder = buffer.split("\n", 1)
        parts = startLine.strip().split("|")
        if len(parts) != 4 or parts[0] != "START":
            raise ConnectionError("Server sent an unexpected start message.")

        app.withdraw()
        playGame(int(parts[1]), int(parts[2]), parts[3], client, remainder)
        app.destroy()
    except Exception as exc:
        client.close()
        errorLabel.config(text=f"Error: {exc}")
        errorLabel.update()


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Show the window that asks for the server IP and port.
# Pre:                      The client is being started from the pong folder.
# Post:                     The tk main loop is running.
# =================================================================================================
def startScreen() -> None:
    app = tk.Tk()
    app.title("Server Info")

    image = tk.PhotoImage(file="./assets/images/logo.png")

    titleLabel = tk.Label(image=image)
    titleLabel.grid(column=0, row=0, columnspan=2)

    ipLabel = tk.Label(text="Server IP:")
    ipLabel.grid(column=0, row=1, sticky="W", padx=8)

    ipEntry = tk.Entry(app)
    ipEntry.grid(column=1, row=1)

    portLabel = tk.Label(text="Server Port:")
    portLabel.grid(column=0, row=2, sticky="W", padx=8)

    portEntry = tk.Entry(app)
    portEntry.grid(column=1, row=2)

    errorLabel = tk.Label(text="")
    errorLabel.grid(column=0, row=4, columnspan=2)

    joinButton = tk.Button(text="Join", command=lambda: joinServer(ipEntry.get(), portEntry.get(), errorLabel, app))
    joinButton.grid(column=0, row=3, columnspan=2)

    app.mainloop()

if __name__ == "__main__":
    startScreen()
