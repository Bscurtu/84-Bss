# PROCS #

## FAMILY ##
### Parent process does not wait ###
The children go to "State:  Z (zombie)" as the manual states: "A child that terminates, but has not been waited for becomes a "zombie"".
The kernel keeps minimal information about the zombie, however it also consumes one a slot in the kernel table, as a result, if many zombies are created, the kernel will not be able to create more processes.
If the parent finished, the zombie will be adopted by Init or by the nearest subreaper.

### Adopting children processes ###

In this process prctl is involved, all the details about this process are overwhelming, but the most important to know now is: PR_SET_CHILD_SUBREAPER.
prctl(PR_SET_CHILD_SUBREAPER, set);
If set >= 0 this process is set to be a subreaper, this means that any zombie will be his child.
As a result of that if a getppid is run after being adopted by the subreaper it will get the pid of the subreaper.

The subreaper atribute won't be inheritated by fork children but it will be by execve.

### Printf buffer ###
When calling a children with fork, if printf had something in the buffer, it will be printed by the parent and the first children called.
This is because all the data is copied and both will have the same in the buffer.
This can be fixed adding a "\n" to printf, or using fflush().

## Others ##

I am taking a long time to do this part of the roadmap, this is because the large amount of information and details needed to understand it, I wanted to delve into every part of it.
Things like cat returning 0 on success, but when input is not correct it returns 1. However, if 2 files or directions are used and none exit it will return 2, and successively.
What is an RTOS (partly related and learnt a lot about them: https://ubuntu.com/blog/real-time-linux-vs-rtos is really usefull).
And i'm new to fork and execve topics, so understanding processes, childrens and also pipes is something that takes time.
For some parts Libft is really useful as you can modify or reuse parts of it.


# Changes after redo of rawio #

## Family ##
Now tha father launches all children at once and waits them with this loop:
`while ((pid = waitpid(-1, &returned, 0)) > 0)
	printf("Stopped: %d, with code %i\n", pid,  WEXITSTATUS(returned));`
This loop makes the father wait for all children. I was curious about this part in the man:
`
The value of pid can be:

< -1
meaning wait for any child process whose process group ID is equal to the absolute value of pid.

-1
meaning wait for any child process.
`
Specially on how does the program know or remember whose children are their, and I found the different numbers that a program or proccess can have:
1. PID: own number, unique while running (gets reused after some time because PID keeps growing until restarts).
2. PPID: Parent PID, very straight forward.
3. PGID: Group ID, share signals.
4. SID: Session ID, its a collection of processes, an example is a terminal, processes are part of the SID that their PGID makes part.
5. UID: User ID.
6. EUID: Attribute of a process, it is used to determinate permissions like the access to files.

## run ##
The main change was using envp, it is using envp, after using strace to see how
programs are called it was notorius that all programs use a third argument which I had nulled, example:
Normal command: execve("/usr/bin/ls", ["ls"], 0x7ffc969a0340 /* 27 vars */) = 0.
With run: [pid  9320] execve("/usr/bin/ls", ["ls"], NULL) = 0.

The manual states this:
	1. On Linux, argv and envp can be specified as NULL.  In both cases,
	this has the same effect as specifying the argument as a pointer
	to a list containing a single null pointer.  Do not take advantage
	of this nonstandard and nonportable misfeature!  On many other
	UNIX systems, specifying argv as NULL will result in an error
	(EFAULT).  Some other UNIX systems treat the envp==NULL case the
	same as Linux.

	2. Note, however, that the use of a third argument to the main
	function is not specified in POSIX.1; according to POSIX.1, the
	environment should be accessed via the external variable
	environ(7).

So it is a little tricky, what it means with the first point 1 is this:
On linux it automatically gets this -> execve("/usr/bin/ls", ["ls"], NULL) to -> execve("/usr/bin/ls", ["ls"], {NULL})
but in other systems it does not, an example is MAC.
I was really curious why do we have **envp as well as environ, it seems its for getting a child or process another enviroment.

### New discover while changing run ###
strace -e inject=clone:error=EAGAIN:when=3
You can select a syscall to fail, I found it quite useful for fork (and also future mallocs) because they do not fail commonly, at least by personal experience they don't.

### Procs state ###
Right now I am really proud of being able to do and understand these topics, however, when maintaining the code I realised that this part of Linux kernel coding style was not respected:
>The maximum length of a function is inversely proportional to the complexity and indentation level of that function. So, if you have a conceptually simple function that is just one long (but simple) case-statement, where you have to do lots of small things for a lot of different cases, it’s OK to have a longer function.

In the near future the code will be refactorized.

## Finishing procs ##
Procs has been almost finished (some refactoring and edge cases are still not fully done). However, today 27/12/2026 is the day that I finished pgdemo.
This has been a really interesting topic, compared to rawio which I knew before how it mostly work (safe read and write were not taught in Uni or 42, but these are easy to understand). Procs gave me an inside view of how the terminal launches and handles programs, it needs to be flawle	ss because one problem can get to a snowball going downhill and making everything stop.
I'll give PSH an overview, but I won't start until middle/late January because of university exams, procs helped me to distract myself when I spent lots of hours studing, but PSH will be very complex to do while having the finals. Maybe I will continue with some OFS.