#import <Cocoa/Cocoa.h>
#import <unistd.h>
#import <fcntl.h>
#import <errno.h>
#import <stdlib.h>
#import <string.h>
#import <stdio.h>
// Original local launcher for a separately built native executable.
int main(int argc, const char *argv[]) {
 @autoreleasepool {
    NSURL *resource=[NSBundle.mainBundle URLForResource:@"Launch" withExtension:@"plist"];
    NSDictionary *d=resource?[NSDictionary dictionaryWithContentsOfURL:resource]:nil;
    NSString *binary=d[@"binary"], *data=d[@"data"], *state=d[@"state"];
    NSArray *args=d[@"arguments"];
    NSFileManager *fm=NSFileManager.defaultManager;
    BOOL dir=NO;
    if ([binary isKindOfClass:NSString.class] && [data isKindOfClass:NSString.class] &&
        [state isKindOfClass:NSString.class] && [args isKindOfClass:NSArray.class] &&
        [fm isExecutableFileAtPath:binary] && [fm fileExistsAtPath:data isDirectory:&dir] && dir &&
        [fm fileExistsAtPath:state isDirectory:&dir] && dir) {
        BOOL valid=YES;
        for (id a in args) if (![a isKindOfClass:NSString.class]) valid=NO;
        if (valid && chdir(state.fileSystemRepresentation)==0) {
            int fd=open([[state stringByAppendingPathComponent:@"Launch.log"] fileSystemRepresentation],O_CREAT|O_WRONLY|O_APPEND,0600);
            if(fd>=0){dup2(fd,STDOUT_FILENO);dup2(fd,STDERR_FILENO);if(fd>2)close(fd);}
            char **v=calloc(args.count+2,sizeof(char *));
            if(v){v[0]=strdup(binary.fileSystemRepresentation);
                for(NSUInteger i=0;i<args.count;i++)v[i+1]=strdup([args[i] UTF8String]);
                execv(v[0],v);
                perror("Studio native launch");}
        }
    }
    [NSApplication sharedApplication];
    NSAlert *alert=[NSAlert new];
    alert.messageText=@"Can't start the native application";
    alert.informativeText=@"Keep the original Studio build folder, SDK and extracted data in place. See Build.log and launch-state/Launch.log in the build folder.";
    [alert runModal];return 1;
 }
}
