
NAME = pgdemo

OBJS = pgdemo.c arguments.c command.c

CC = cc
CFLAGS = -Werror -Wextra -Wall -std=c17 -D_DEFAULT_SOURCE

all: $(NAME)
$(NAME): $(OBJS:.c=.o)

clean:
	$(RM) *.o
fclean: clean
	rm $(NAME) $(OTHER)
re: fclean all

.PHONY: all clean fclean re