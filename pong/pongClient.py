# =================================================================================================
# Contributing Authors:	    Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Email Addresses:          brenna.lambert@uky.edu, daniel.keetam@uky.edu, dmmc271@uky.edu
# Date:                     11/28/26
# Purpose:                  
# Misc:                     
# =================================================================================================

import pygame
import tkinter as tk
import sys
import socket
import threading 

from assets.code.helperCode import *
 
import threading

# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Continuously read state packets from the server on a background thread.
# Pre:                      Connected TCP socket `client` and initialized `shared_state` dict/lock.
# Post:                     Updates `shared_state` with the newest opponent paddle, ball, and score.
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
            data = client.recv(1024)
            if not data:
                break
            buffer += data.decode("utf-8")
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                parts = line.strip().split("|")
                if len(parts) == 10:
                    msg_type, opp_y, opp_mov, bx, by, bxv, byv, ls, rs, sync_val = parts
                    if msg_type == "STATE":
                        with state_lock:
                            shared_state["opp_y"] = int(float(opp_y))
                            shared_state["opp_moving"] = opp_mov
                            shared_state["ball_x"] = int(float(bx))
                            shared_state["ball_y"] = int(float(by))
                            shared_state["ball_xvel"] = float(bxv)
                            shared_state["ball_yvel"] = float(byv)
                            shared_state["l_score"] = int(ls)
                            shared_state["r_score"] = int(rs)
                            shared_state["sync"] = int(sync_val)
                            shared_state["has_update"] = True
    except Exception as exc:
        print(f"Receive thread stopped: {exc}")



# This is the main game loop.  For the most part, you will not need to modify this.  The sections
# where you should add to the code are marked.  Feel free to change any part of this project
# to suit your needs.
def playGame(screenWidth:int, screenHeight:int, playerPaddle:str, client:socket.socket) -> None:
    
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
        "opp_moving": "",
        "ball_x": int(screenWidth / 2),
        "ball_y": int(screenHeight / 2),
        "ball_xvel": -5,
        "ball_yvel": 0,
        "l_score": 0,
        "r_score": 0,
        "sync": 0,
        "has_update": False,
    }
    threading.Thread(
        target=receive_updates,
        args=(client, shared_state, state_lock),
        daemon=True
    ).start()

    while True:
        # Wiping the screen
        screen.fill((0,0,0))

        # Getting keypress events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_DOWN:
                    playerPaddleObj.moving = "down"

                elif event.key == pygame.K_UP:
                    playerPaddleObj.moving = "up"

            elif event.type == pygame.KEYUP:
                playerPaddleObj.moving = ""

        # =========================================================================================
        #Your code here to send an update to the server on your paddle's information,
        # where the ball is and the current score.
        # Feel free to change when the score is updated to suit your needs/requirements
        with state_lock:
            if shared_state["has_update"]:
                opponentPaddleObj.rect.y = int(shared_state["opp_y"])
                opponentPaddleObj.moving = str(shared_state["opp_moving"])
                remote_sync = int(shared_state["sync"])
                if remote_sync > sync or (remote_sync == sync and playerPaddle == "right"):
                    ball.rect.x = int(shared_state["ball_x"])
                    ball.rect.y = int(shared_state["ball_y"])
                    ball.xVel = int(shared_state["ball_xvel"])
                    ball.yVel = int(shared_state["ball_yvel"])
                    lScore = int(shared_state["l_score"])
                    rScore = int(shared_state["r_score"])
                    sync = remote_sync
                shared_state["has_update"] = False

        # =========================================================================================

        # Update the player paddle and opponent paddle's location on the screen
        for paddle in [playerPaddleObj, opponentPaddleObj]:
            if paddle.moving == "down":
                if paddle.rect.bottomleft[1] < screenHeight-10:
                    paddle.rect.y += paddle.speed
            elif paddle.moving == "up":
                if paddle.rect.topleft[1] > 10:
                    paddle.rect.y -= paddle.speed

        # If the game is over, display the win message
        if lScore > 4 or rScore > 4:
            winText = "Player 1 Wins! " if lScore > 4 else "Player 2 Wins! "
            textSurface = winFont.render(winText, False, WHITE, (0,0,0))
            textRect = textSurface.get_rect()
            textRect.center = ((screenWidth/2), screenHeight/2)
            winMessage = screen.blit(textSurface, textRect)
        else:

            # ==== Ball Logic =====================================================================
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
                
            # If the ball hits a paddle
            if ball.rect.colliderect(playerPaddleObj.rect):
                bounceSound.play()
                ball.hitPaddle(playerPaddleObj.rect.center[1])
            elif ball.rect.colliderect(opponentPaddleObj.rect):
                bounceSound.play()
                ball.hitPaddle(opponentPaddleObj.rect.center[1])
                
            # If the ball hits a wall
            if ball.rect.colliderect(topWall) or ball.rect.colliderect(bottomWall):
                bounceSound.play()
                ball.hitWall()
            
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
        
        # This number should be synchronized between you and your opponent.  If your number is larger
        # then you are ahead of them in time, if theirs is larger, they are ahead of you, and you need to
        # catch up (use their info)
        sync += 1
        # =========================================================================================
        #Send your server update here at the end of the game loop to sync your game with your
        # opponent's game
        state_msg = (
            f"STATE|{playerPaddleObj.rect.y}|{playerPaddleObj.moving}|"
            f"{ball.rect.x}|{ball.rect.y}|{ball.xVel}|{ball.yVel}|"
            f"{lScore}|{rScore}|{sync}\n"
        )
        try:
            client.sendall(state_msg.encode("utf-8"))
        except OSError:
            pass

        # =========================================================================================




# This is where you will connect to the server to get the info required to call the game loop.  Mainly
# the screen width, height and player paddle (either "left" or "right")
# If you want to hard code the screen's dimensions into the code, that's fine, but you will need to know
# which client is which
def joinServer(ip:str, port:str, errorLabel:tk.Label, app:tk.Tk) -> None:
    # Purpose:      This method is fired when the join button is clicked
    # Arguments:
    # ip            A string holding the IP address of the server
    # port          A string holding the port the server is using
    # errorLabel    A tk label widget, modify it's text to display messages to the user (example below)
    # app           The tk window object, needed to kill the window
    
    # Create a socket and connect to the server
    # You don't have to use SOCK_STREAM, use what you think is best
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
                raise ConnectionError("Server closed before game started.")
            buffer += chunk.decode("utf-8")

        start_line, _ = buffer.split("\n", 1)
        msg_type, width_str, height_str, playerPaddle = start_line.strip().split("|")

        app.withdraw()
        playGame(int(width_str), int(height_str), playerPaddle, client)
        app.destroy()
    except Exception as exc:
        client.close()
        errorLabel.config(text=f"Error: {exc}")
        errorLabel.update()


# This displays the opening screen, you don't need to edit this (but may if you like)
def startScreen():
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
    
    # Uncomment the line below if you want to play the game without a server to see how it should work
    # the startScreen() function should call playGame with the arguments given to it by the server this is
    # here for demo purposes only
    # playGame(640, 480,"left",socket.socket(socket.AF_INET, socket.SOCK_STREAM))
