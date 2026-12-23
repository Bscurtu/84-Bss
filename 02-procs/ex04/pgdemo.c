
#include "pgdemo.h"

static void free_av(char **command_av)
{
	for (size_t i = 0; command_av[i]; i++)
	{
		printf(">%s\n", command_av[i]);
		free(command_av[i]);
	}
	free(command_av);
}

int main(int ac, char **av)
{
	char *full_command;
	char **command_av;

	if (ac < 2)
		return (1);
	if ((full_command = full_path(av[1])) == NULL)
	{
		printf("%s\n", strerror(errno));
		return (1);
	}
	if ((command_av = arguments(ac, av)) == NULL)
	{
		free(full_command);
		return (1);
	}
	printf("%s\n", full_command);
	free(full_command);
	free_av(command_av);
	return (0);
}