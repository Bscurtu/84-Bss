
#ifndef RUN_H
	#define PGDEMO_H
	#include <stdio.h>
	#include <unistd.h>
	#include <stdlib.h>
	#include <string.h>

	#include <stdio.h>
	#include <limits.h>
	#include <string.h>
	#include <unistd.h>
	#include <stdlib.h>
	#include <errno.h>
	#include <stdlib.h>
	#include <sys/types.h>
	#include <sys/wait.h>
	#include <sys/time.h>
	#include <sys/resource.h>

	char *full_path(char *command);
	char **arguments(int ac, char **av);
#endif