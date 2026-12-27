#include <stdio.h>

int main()
{
    char ch;
    printf("Enter your elemer like(ASCII)\n");
    scanf("%c", &ch);
    if (ch >= 'A' && ch <= 'Z')
    {
        printf("capitiol later \n");
    }else if (ch >= 'a' && ch <= 'z')
    {
        printf("small later \n");
    }else if (ch >= '0' && ch <= '9')
    {
        printf("digite later \n");
       
    }else {
        printf("Oprater\n");
    }
    
    
    

    return 0;
}