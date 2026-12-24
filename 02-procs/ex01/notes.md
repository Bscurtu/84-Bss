
## Run ##
For this specific part I added a seg_fault.c file, it will create a seg_fault executable to test what the program does under such error.
It can be created using 'make seg_fault'

## Late changes ##
### Null check ###
While doing PGDEMO (ex04) I went back to run.c to check some things (because I'm reusing code from it), and I've found that one condition that checked the validity of getenv was not working, it needed to return -1 and it didn't, so it was changed.
I've only noticed after checking the ls command with valgrind, which seems to have a lot of memory leaks:

>LEAK SUMMARY:\
>==19563==    definitely lost: 8 bytes in 1 blocks\
>==19563==    indirectly lost: 43,665 bytes in 68 blocks\
>==19563==      possibly lost: 1,203,865 bytes in 147 blocks\
>==19563==    still reachable: 2,868,928 bytes in 13,468 blocks\
>==19563==         suppressed: 0 bytes in 0 blocks

Note that this was the worse posible command:\
valgrind -s --leak-check=full ls -R /

``Some people state that freeing memory in fast commands is not worth it. I think I'm not ready to make a statement about it.``
https://www.reddit.com/r/linux/comments/194ca3/ls_and_valgrind_academic_question/

### Other changes: ###
>1. I tought about adding a flag to allow other global variables but in the: The GNU C Library Reference Manual, for version 2.44, PATH is global standard variable so it is common to most devices. This will not be implemented
>2. Helper function name changed (it is obvius is a helper) to -> count_and_malloc, count x words and do the malloc, its better.
>3. In the print_command part, changes from literal numbers to EACCES and other macros.
>4. Checking with access not only execve.
>5. Checking if fork() worked properly.
>6. Last change (24/12/2026) -> Redo with pgdemo strategy, simpler, cleaner and safer. Also I removed the segfault part