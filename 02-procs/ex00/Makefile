
NAME = family

OBJS = family.c

COMPILER = cc

CFLAGS= -Wall -Wextra -Werror -std=c17 -D_DEFAULT_SOURCE

all: $(NAME)
$(NAME): $(OBJS:.c=.o)
clean:
	$(RM) *.o
fclean: clean
	rm $(NAME)
re: fclean all

.PHONY: all clean fclean re