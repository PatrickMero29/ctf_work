#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/ptrace.h>
#include <sys/wait.h>
#include <sys/user.h>
#include <sys/types.h>
#include <fcntl.h>
#include <errno.h>

static long peek(pid_t pid, unsigned long addr){
    errno=0;
    long v = ptrace(PTRACE_PEEKTEXT, pid, (void*)addr, 0);
    return v;
}
static void poke(pid_t pid, unsigned long addr, long val){
    ptrace(PTRACE_POKETEXT, pid, (void*)addr, (void*)val);
}

unsigned long get_base(pid_t pid, const char* binpath){
    char path[64]; sprintf(path, "/proc/%d/maps", pid);
    FILE* f = fopen(path,"r");
    char line[512];
    unsigned long base = 0;
    while(fgets(line,sizeof(line),f)){
        if(strstr(line, binpath) && !base){
            sscanf(line, "%lx-", &base);
            break;
        }
    }
    fclose(f);
    return base;
}

void dump_mem(pid_t pid, unsigned long addr, int n){
    for(int i=0;i<n;i+=8){
        long v = peek(pid, addr+i);
        printf("  [%#lx] = %016lx\n", addr+i, (unsigned long)v);
    }
}

int main(int argc, char** argv){
    // argv[1] = path to binary, argv[2] = input string to send on stdin
    const char* binpath = argv[1];
    const char* input = argv[2];

    int inpipe[2];
    pipe(inpipe);

    pid_t pid = fork();
    if(pid==0){
        dup2(inpipe[0], 0);
        close(inpipe[0]); close(inpipe[1]);
        ptrace(PTRACE_TRACEME,0,0,0);
        execl(binpath, binpath, NULL);
        perror("exec"); _exit(1);
    }
    close(inpipe[0]);
    write(inpipe[1], input, strlen(input));
    write(inpipe[1], "\n", 1);

    int status;
    waitpid(pid, &status, 0); // initial stop after execve

    unsigned long base = get_base(pid, binpath);
    printf("base = %#lx\n", base);

    // breakpoint offsets (from objdump, relative to file base, PIE so add base)
    unsigned long offsets[] = {0x1283 /*call fork*/, 0x129a /* after fork, parent path start*/, 0x12e8 /*jle 16e0 read<=0 check*/, 0x1317 /*cmp rbx,0x18 after read loop*/, 0x16c1 /* test rbx,rbx final decision*/, 0};
    unsigned long addrs[8];
    long saved[8];
    int nbp = 0;
    for(int i=0; offsets[i]; i++){
        unsigned long a = base + offsets[i];
        long orig = peek(pid, a);
        saved[nbp] = orig;
        long trapval = (orig & ~0xffL) | 0xCC;
        poke(pid, a, trapval);
        addrs[nbp] = a;
        nbp++;
    }

    int sig_to_deliver = 0;
    for(int iter=0; iter<2000; iter++){
        ptrace(PTRACE_CONT, pid, 0, (void*)(long)sig_to_deliver);
        sig_to_deliver = 0;
        waitpid(pid, &status, 0);
        if(WIFEXITED(status)){ printf("child exited: %d\n", WEXITSTATUS(status)); break; }
        if(!WIFSTOPPED(status)) { printf("unexpected stop\n"); break; }
        int stopsig = WSTOPSIG(status);
        if(stopsig != SIGTRAP){
            static int sigill_count = 0;
            if(stopsig == 4){
                sigill_count++;
                if(sigill_count <= 5 || sigill_count % 20 == 0){
                    struct user_regs_struct r2;
                    ptrace(PTRACE_GETREGS, pid, 0, &r2);
                    printf("[SIGILL #%d at rip=%#llx (off=%#llx)]\n", sigill_count, r2.rip, r2.rip-base);
                }
            } else {
                printf("[non-trap stop, sig=%d]\n", stopsig);
            }
            sig_to_deliver = stopsig;
            continue;
        }
        struct user_regs_struct regs;
        ptrace(PTRACE_GETREGS, pid, 0, &regs);
        unsigned long hitaddr = regs.rip - 1;
        int idx=-1;
        for(int i=0;i<nbp;i++) if(addrs[i]==hitaddr){ idx=i; break; }
        if(idx<0){ printf("stopped (trap) at unknown addr %#lx, continuing\n", hitaddr); continue; }
        printf("== hit bp[%d] at file-offset %#lx ==\n", idx, hitaddr-base);
        printf("rax=%llx rbx=%llx rcx=%llx rdx=%llx rsi=%llx rdi=%llx rbp=%llx rsp=%llx\n",
            regs.rax,regs.rbx,regs.rcx,regs.rdx,regs.rsi,regs.rdi,regs.rbp,regs.rsp);
        printf("r8=%llx r9=%llx r10=%llx r11=%llx r12=%llx r13=%llx r14=%llx r15=%llx\n",
            regs.r8,regs.r9,regs.r10,regs.r11,regs.r12,regs.r13,regs.r14,regs.r15);

        // restore original byte, step over, reinsert breakpoint
        regs.rip = hitaddr;
        ptrace(PTRACE_SETREGS, pid, 0, &regs);
        poke(pid, hitaddr, saved[idx]);
        ptrace(PTRACE_SINGLESTEP, pid, 0, 0);
        waitpid(pid, &status, 0);
        if(WIFEXITED(status)){ printf("child exited during step: %d\n", WEXITSTATUS(status)); break; }
        long trapval = (saved[idx] & ~0xffL) | 0xCC;
        poke(pid, hitaddr, trapval);
    }
    return 0;
}