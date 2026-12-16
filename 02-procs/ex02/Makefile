
NAME = pipeline

OBJS = pipeline.c run.c ft_strjoin.c ft_split.c
SEG_F = seg_fault.c

COMPILER = cc

CFLAGS= -Wall -Wextra -Werror -std=c17 -D_DEFAULT_SOURCE

all: $(NAME)
$(NAME): $(OBJS:.c=.o)

clean:
	$(RM) *.o
fclean: clean
	rm $(NAME) $(OTHER) seg_fault
re: fclean all

.PHONY: all clean fclean re