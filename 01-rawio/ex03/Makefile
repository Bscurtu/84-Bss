
NAME = mtail

OBJS = extras.c open_file.c args.c print_lines.c reader.c  mtail.c pipe.c

COMPILER = cc

CFLAGS= -Wall -Wextra -Werror -std=c17 -D_DEFAULT_SOURCE

all: $(NAME)
$(NAME): extras.o open_file.o args.o print_lines.o reader.o mtail.o pipe.o
clean:
	$(RM) *.o
fclean: clean
	rm $(NAME)
re: fclean all

.PHONY: all clean fclean re