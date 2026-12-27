#include <stdio.h>

void hello(char name[])
{
    printf("Hello %s\n", name);
}

int main()
{

    char arr[50];
    printf("Enter a name : \n");
    scanf("%s", arr);
    hello(arr);
    return 0;
}