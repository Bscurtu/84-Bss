
NAME = run

SRCS = ft_split.c ft_strjoin.c pipeline.c run.c
OBJS = $(SRCS:.c=.o)

CC = cc
SANITIZERS = -fsanitize=address,undefined
CFLAGS = -Werror -Wextra -Wall -std=c17 -D_DEFAULT_SOURCE -g $(SANITIZERS)
LDFLAGS = $(SANITIZERS)

all: $(NAME)

$(NAME): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $(NAME) $(LDFLAGS)

clean:
	$(RM) $(OBJS)

fclean: clean
	$(RM) $(NAME) $(OTHER)

re: fclean all

.PHONY: all clean fclean re