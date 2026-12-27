
# pgdemo #
I already have a simple but working version of pgdemo, however, after changing run and other parts of procs I prefer to redo it.
This first upload is a clean first part that constructs the command and arguments.
Once pgdemo is ready with well done and clean code, run and pipeline will be changed with the same philosophy.

The output right now is:
>**full_command_path** \
>\> *av_command[0]*\
>\> *av_command(1)*\
...

Example of running **"./pgdemo ls -Rl ../"**
> /usr/bin/ls\
> \>ls \
> \>-Rl \
> \>../

Note that the code is implementing things from Linux Kernel Coding Style like limiting each line to 80 characters. But, I am not confortable with the brackets use of this style, the use of:
> if (x)\
>{\
>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Do_that()\
>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Do_other()\
>}

is way simpler to read than:
> if (x){\
>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Do_that()\
>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Do_other()\
>}

Keeping an empty line between instructions and the if makes it clear in a fast glance what line is the if in. And the GNU coding standard does it like I do.

## Types of id: ##

### Setpgid(pid, pgid) ###
It sets the pgid (process group id) of the process "pid" to pgid.

### getpgid(pid) ###
Gets the pgid of the pid, if pid is 0 gets the current proccess.

### tcgetpgrp(fd) ###
Gets the proccess group id of the terminal associated with fd

### tcsetpgrp(fd, pgrp) ###
Set the proccess group id of the terminal associated with fd

### isatty(fd) ###
Tests if fd is a terminal or not (return 1 true 0 false).

## Sanitizers ##
After an invalid free error (easy to fix), I was checking if the compiler had a way to check if there is any valgrind alternative with more detailed output.
Sanitazers are compiler owned, and cc (which in my pc is gcc, but I still use cc to make it compatible with others easily), seems to not have a memory sanitizer, but it has address and undefined.
The details are easy to read and understand compared to valgrind.
I added the sanitizers to the makefile, improved it and fixed the edge case with the invalid free().

## Version 2 ##
The foundations of pgdemo are the execution of commands, so I started doing a strong first part (the first commit).
Then the new challenge started, understanding the terminal and how a child and father play ping pong with the ownership.
First is to set the signals, I could do a little function with an int to check if it is set or deset, however, as in most difficult parts of the roadmap, I prefer something with a little more lines than something harder to understand.
The hardest part of pgdemo whas using correctly 'tcsetpgrp()' in both father and child.