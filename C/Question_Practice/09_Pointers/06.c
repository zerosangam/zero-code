
#include <stdio.h>

int main()
{
    char str[]="ucpicomwoct";
    for (int i = 0; i < strlen(str); i++)
    {
        str[i]=str[i]-2;
    }
    
    printf("%s\n",str);
    
    return 0;
}